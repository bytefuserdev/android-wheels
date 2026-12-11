import sys
from android_wheels.cli import main
main(["inspect-sdist", *sys.argv[1:]])
