""" run an analysis script with config overrides: run_with.py KEY=VALUE ... SCRIPT ARGS... """
import sys, runpy
from plutos.hephaistos import config
args = sys.argv[1:]
while '=' in args[0]:
    key, value = args.pop(0).split('=')
    setattr(config, key, type(getattr(config, key))(float(value)))
sys.argv = args
runpy.run_path(args[0], run_name='__main__')
