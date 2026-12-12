// One serial Python worker per MCP connection, in the desktop's cgroup.
// Only the worker owner touches child state. The reader can always deliver
// pings and cancellation, even when the worker pipe is full.
package main

import (
	"bufio"
	"bytes"
	"context"
	_ "embed"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"os/exec"
	"os/signal"
	"path/filepath"
	"slices"
	"strconv"
	"strings"
	"syscall"
	"time"
)

//go:embed tool.json
var tool json.RawMessage

type object = map[string]any

var (
	root       = filepath.Dir(os.Args[0])
	python     = os.Args[1]
	state      = os.Args[2]
	seconds, _ = strconv.ParseFloat(os.Args[3], 64)
	invalid    = os.Args[4]
	limit      = time.Duration(min(seconds, 365*86400) * 1e9)
	versions   = []string{"2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"}
)

const reset = "The Python worker stopped. Python variables were reset."
const restarted = "The desktop was restarted. Open apps and Python variables were reset."

type request struct {
	id     any
	code   string
	ctx    context.Context
	cancel context.CancelFunc
}

type reply struct {
	Started, Stale, Error bool
	Text                  string
	Images                []string
}

func failed(text string) reply { return reply{Error: true, Text: text} }

func lock(name string, mode int) (*os.File, error) {
	f, err := os.OpenFile(filepath.Join(state, name), os.O_CREATE|os.O_RDWR|syscall.O_NOFOLLOW, 0600)
	if err != nil {
		return nil, err
	}
	if err = syscall.Flock(int(f.Fd()), mode); err != nil {
		f.Close()
		return nil, err
	}
	return f, nil
}

type desktop struct {
	client        *os.File
	child         *exec.Cmd
	in            io.WriteCloser
	out           <-chan reply
	env           []string
	lease, notice string
}

func (d *desktop) attach(ctx context.Context) error {
	ctx, cancel := context.WithTimeout(ctx, 55*time.Second)
	defer cancel()
	cmd := exec.CommandContext(ctx, filepath.Join(root, "../bin/agent-desktop"), "_env")
	cmd.Env = slices.DeleteFunc(os.Environ(), func(s string) bool { return strings.HasPrefix(s, "AGENT_DESKTOP_ID=") })
	cmd.WaitDelay = time.Second
	data, err := cmd.Output()
	if ctx.Err() != nil {
		return fmt.Errorf("The desktop did not start within %g s. Retry the call.", seconds)
	}
	if err != nil {
		if exit, ok := err.(*exec.ExitError); ok && len(exit.Stderr) > 0 {
			return errors.New(strings.TrimSpace(string(exit.Stderr)))
		}
		return err
	}
	if d.client == nil {
		d.client, err = lock("client.lock", syscall.LOCK_SH)
		if err != nil {
			return err
		}
	}
	var lease string
	d.env = nil
	for _, pair := range strings.Split(string(data), "\x00") {
		key, value, ok := strings.Cut(pair, "=")
		if !ok || key == "_" || key == "PWD" || key == "OLDPWD" || key == "SHLVL" {
			continue
		}
		if key == "AGENT_DESKTOP_LEASE_ID" {
			lease = value
		}
		d.env = append(d.env, pair)
	}
	if lease == "" {
		return errors.New("Missing desktop lease.")
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	child := exec.Command(python, "-Bu", filepath.Join(root, "worker.py"))
	child.Env = d.env
	child.SysProcAttr = &syscall.SysProcAttr{Setpgid: true}
	child.Stderr = os.Stderr
	input, err := child.StdinPipe()
	if err != nil {
		return err
	}
	stream, err := child.StdoutPipe()
	if err != nil {
		input.Close()
		return err
	}
	if err = child.Start(); err != nil {
		return err
	}
	if d.lease != "" && lease != d.lease {
		d.notice = restarted
	}
	output := make(chan reply, 2) // At most one acknowledgment and one reply.
	d.lease, d.child, d.in, d.out = lease, child, input, output
	go func() {
		defer close(output)
		reader := bufio.NewReader(stream)
		for {
			line, err := reader.ReadBytes('\n')
			var message reply
			if err != nil || json.Unmarshal(line, &message) != nil {
				return
			}
			output <- message
		}
	}()
	return nil
}

func (d *desktop) stop(release bool) {
	if d.child == nil {
		return
	}
	// Retain the process identity until its group is signalled and it is reaped.
	syscall.Kill(-d.child.Process.Pid, syscall.SIGKILL)
	d.child.Wait()
	d.child, d.in, d.out, d.notice = nil, nil, nil, reset
	if release {
		ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
		defer cancel()
		cleanup := exec.CommandContext(ctx, python, "-B", filepath.Join(root, "worker.py"), "release")
		cleanup.Env = d.env
		cleanup.Run()
	}
}

func (d *desktop) run(r request) reply {
	if invalid != "" {
		return failed(invalid)
	}
	if r.ctx.Err() != nil {
		return failed("An earlier call was still running, so this one did not start. Retry the call.")
	}
	if err := os.MkdirAll(state, 0700); err != nil {
		return failed(err.Error())
	}
	batch, err := lock("batch.lock", syscall.LOCK_EX|syscall.LOCK_NB)
	if err != nil {
		return failed("The desktop is busy. Retry after the current batch or takeover.")
	}
	defer batch.Close()
	for attempt := 0; attempt < 2; attempt++ {
		if d.child == nil {
			if err := d.attach(r.ctx); err != nil {
				return failed(err.Error())
			}
		}
		if r.ctx.Err() != nil {
			return failed("Request cancelled")
		}
		// Never reissue code after the worker has acknowledged it.
		go func(input io.Writer) { json.NewEncoder(input).Encode(object{"code": r.code}) }(d.in)
		started := false
	wait:
		for {
			select {
			case <-r.ctx.Done():
				d.stop(true)
				if !errors.Is(r.ctx.Err(), context.Canceled) {
					d.notice = ""
				}
				return failed(fmt.Sprintf("The call ran longer than %g s and was stopped. Python variables were reset. The desktop and its apps are still running. Split long waits across calls.", seconds))
			case result, ok := <-d.out:
				if !ok || result.Stale {
					d.stop(started)
					if started {
						d.notice = ""
						return failed("The Python worker exited during the call. Python variables were reset. Check windows() before retrying.")
					}
					break wait
				}
				if result.Started {
					started = true
					continue
				}
				if d.notice != "" {
					result.Text = d.notice + "\n" + result.Text
					d.notice = ""
				}
				return result
			}
		}
	}
	return failed("The private desktop changed again while attaching. Retry the call.")
}

func (d *desktop) work(jobs <-chan request, results chan<- reply) {
	defer close(results)
	defer d.stop(false)
	for {
		select {
		case r, ok := <-jobs:
			if !ok {
				return
			}
			results <- d.run(r)
		case <-d.out:
			// An idle worker can disappear on a desktop stop.
			d.stop(false)
		}
	}
}

// The MCP loop owns stdout, negotiation and the queue. Time spent in the
// queue counts against the deadline, and only the active call owns input.
var encoder = json.NewEncoder(os.Stdout)

func send(id any, value any) {
	encoder.Encode(object{"jsonrpc": "2.0", "id": id, "result": value})
}
func reject(id any, code int, message string) {
	encoder.Encode(object{"jsonrpc": "2.0", "id": id, "error": object{"code": code, "message": message}})
}
func toolResult(id any, r reply) {
	content := make([]object, 0, len(r.Images)+1)
	if r.Text != "" {
		content = append(content, object{"type": "text", "text": r.Text})
	}
	for _, data := range r.Images {
		content = append(content, object{"type": "image", "mimeType": "image/png", "data": data})
	}
	send(id, object{"content": content, "isError": r.Error})
}

func validID(id any) bool {
	switch v := id.(type) {
	case string:
		return true
	case json.Number:
		_, err := v.Int64()
		return err == nil
	}
	return false
}

type session struct {
	negotiated, ready bool
	active            *request
	pending           map[any]*request
	queue             []*request
}

func (s *session) command(line []byte) {
	dec := json.NewDecoder(bytes.NewReader(line))
	dec.UseNumber()
	var decoded any
	if dec.Decode(&decoded) != nil || dec.Decode(&struct{}{}) != io.EOF {
		reject(nil, -32700, "Parse error")
		return
	}
	msg, _ := decoded.(object)
	method, ok := msg["method"].(string)
	if !ok || msg["jsonrpc"] != "2.0" {
		reject(nil, -32600, "Invalid request")
		return
	}
	params, _ := msg["params"].(object)
	id, requestID := msg["id"]
	if !requestID {
		switch method {
		case "notifications/initialized":
			s.ready = s.negotiated
		case "notifications/cancelled":
			target := params["requestId"]
			if validID(target) && s.pending[target] != nil {
				s.pending[target].cancel()
				delete(s.pending, target)
				reject(target, -32800, "Request cancelled")
			}
		}
		return
	}
	if !validID(id) {
		reject(nil, -32600, "Invalid request id")
		return
	}
	if s.pending[id] != nil {
		reject(id, -32600, "Duplicate request id")
		return
	}
	if _, exists := msg["params"]; exists && params == nil {
		reject(id, -32602, "Invalid request parameters")
		return
	}
	switch {
	case method == "ping":
		send(id, object{})
	case method == "initialize" && !s.negotiated:
		v, versionOK := params["protocolVersion"].(string)
		_, capsOK := params["capabilities"].(object)
		_, infoOK := params["clientInfo"].(object)
		if !versionOK || !capsOK || !infoOK {
			reject(id, -32602, "Invalid initialization")
			return
		}
		if !slices.Contains(versions, v) {
			v = versions[len(versions)-1]
		}
		s.negotiated = true
		send(id, object{"protocolVersion": v, "capabilities": object{"experimental": object{}, "tools": object{"listChanged": false}}, "serverInfo": object{"name": "pyautogui", "version": "1.0.0"}})
	case !s.ready:
		reject(id, -32600, "Initialize the MCP session first")
	case method == "tools/list":
		send(id, object{"tools": []json.RawMessage{tool}})
	case method == "tools/call":
		args, _ := params["arguments"].(object)
		code, ok := args["code"].(string)
		if params["name"] != "python" {
			toolResult(id, failed(fmt.Sprint("Unknown tool: ", params["name"])))
			return
		}
		if len(args) != 1 || !ok {
			toolResult(id, failed("Input validation error: expected exactly one string argument 'code'."))
			return
		}
		ctx, cancel := context.WithTimeout(context.Background(), limit)
		r := &request{id, code, ctx, cancel}
		s.pending[id] = r
		s.queue = append(s.queue, r)
	default:
		reject(id, -32601, "Method not found")
	}
}

func read(lines chan<- []byte) {
	defer close(lines)
	scanner := bufio.NewReader(os.Stdin)
	for {
		frame, err := scanner.ReadBytes('\n')
		if err != nil {
			return
		}
		lines <- frame
	}
}

func main() {
	d := desktop{}
	if invalid == "" {
		if st, err := os.Stat(state); err == nil && st.IsDir() {
			d.client, _ = lock("client.lock", syscall.LOCK_SH)
		}
	}
	shutdown := make(chan os.Signal, 1)
	signal.Notify(shutdown, syscall.SIGINT, syscall.SIGTERM)
	lines := make(chan []byte)
	jobs := make(chan request)
	results := make(chan reply)
	go read(lines)
	go d.work(jobs, results)
	s := session{pending: map[any]*request{}}
	defer func() {
		for _, r := range s.pending {
			r.cancel()
		}
		close(jobs)
		for range results {
		}
		if d.client != nil {
			d.client.Close()
		}
	}()
	for {
		for s.active == nil && len(s.queue) > 0 {
			r := s.queue[0]
			s.queue[0], s.queue = nil, s.queue[1:]
			if s.pending[r.id] == r {
				s.active = r
				jobs <- *r
			}
		}
		select {
		case <-shutdown:
			return
		case line, ok := <-lines:
			if !ok {
				return
			}
			s.command(line)
		case result := <-results:
			r := s.active
			r.cancel()
			if s.pending[r.id] == r {
				delete(s.pending, r.id)
				toolResult(r.id, result)
			}
			s.active = nil
		}
	}
}
