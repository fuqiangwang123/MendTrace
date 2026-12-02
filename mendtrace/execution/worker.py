"""Trusted image entrypoint. Operation dispatch is added in F007.4."""
import argparse
import json
import time

from .. import __version__

PROTOCOL_VERSION = 1


def main(argv=None):
    parser = argparse.ArgumentParser(prog='mendtrace worker')
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--protocol-version', action='store_true')
    group.add_argument('--idle', action='store_true')
    args = parser.parse_args(argv)
    if args.protocol_version:
        print(json.dumps({'protocol_version': PROTOCOL_VERSION, 'package_version': __version__}))
        return
    # No target code is imported. Containers are explicitly owned and externally
    # stopped by DockerBackend; this entrypoint never evaluates input text.
    while True:
        time.sleep(60)


if __name__ == '__main__':
    main()
