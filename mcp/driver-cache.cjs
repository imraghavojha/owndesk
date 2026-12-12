// Only compile the installed Playwright Node modules. A desktop worker can
// exit with its entire process group before Node's ordinary exit hook runs.
const { enableCompileCache, flushCompileCache } = require('node:module')
if (enableCompileCache && flushCompileCache && !process.env.NODE_COMPILE_CACHE) {
  enableCompileCache(__dirname + '/.venv/driver-cache')
  setImmediate(flushCompileCache)
}
