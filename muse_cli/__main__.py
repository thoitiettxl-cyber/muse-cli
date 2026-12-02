from cli import main  # noqa — cli.py self-registers path
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cli import main
main()
