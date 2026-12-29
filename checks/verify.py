"""Local evaluation port, restricted to the library files and original targeted modules."""
import os, json, re, sys, subprocess as sp, shutil, tempfile, time
from pathlib import Path

HERE=Path(__file__).resolve().parent
def package(case):
    return case.split("__")[-1].rsplit("-",1)[0]
def sources(case):
    return {"pytest":["src/_pytest","src/pytest"],"flask":["src/flask"],"pylint":["pylint"],"django":["django"]}[package(case)]
def envdir(case):
    return HERE / "env" / package(case)
def pythonpath(case):
    return "src" if package(case) in {"pytest","flask"} else "."
def clean(case, root):
    src=HERE/case/"repo"
    cmd=["git","-c","gc.auto=0","clone","--quiet","--no-hardlinks","--no-tags","--no-checkout",str(src),str(root)]
    for c in [cmd,["git","-C",str(root),"checkout","-q","--detach","HEAD"],["git","-C",str(root),"remote","remove","origin"]]:
        sp.run(c,check=True,stdin=sp.DEVNULL,timeout=65,env=dict(PATH="/usr/bin:/bin",GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL="/dev/null"))
    sha=sp.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    if sha!=json.loads((HERE/case/"case.json").read_text())["base_commit"]:raise ValueError("SHA mismatch")
    if package(case)=="pytest":
        # Only the generated setuptools_scm version metadata from the matching published wheel.
        shutil.copyfile(envdir(case)/"lib/python3.11/site-packages/_pytest/_version.py",root/"src/_pytest/_version.py")


