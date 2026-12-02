"""Build a local fixed worker image using a fresh minimal context, never task code."""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--result-file', help='Write build metadata to a new explicit file')
    args = parser.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root))
    from mendtrace.evidence.artifacts import checked_path
    from mendtrace.execution.doctor import IMAGE_ID, DockerCLI, ExecutionUnavailable, doctor

    cli = DockerCLI()
    if not doctor(cli=cli).available:
        raise ExecutionUnavailable('local_linux_docker_required_for_executor_build')
    outputs = checked_path(root / '.local' / 'executor-builds')
    outputs.mkdir(parents=True, exist_ok=True)
    context = Path(tempfile.mkdtemp(prefix='build-', dir=outputs))
    subprocess.run([sys.executable, '-m', 'build', '--wheel', '--outdir', str(context)], cwd=root, check=True)
    shutil.copyfile(root / 'pyproject.toml', context / 'pyproject.toml')
    shutil.copyfile(root / 'docker' / 'Dockerfile.executor', context / 'Dockerfile.executor')
    image_file = context / 'image-id.txt'
    tag = 'mendtrace-executor:build-' + uuid.uuid4().hex
    subprocess.run(cli.argv(['build', '--pull=false', '--iidfile', str(image_file), '--tag', tag,
                              '--file', str(context / 'Dockerfile.executor'), str(context)]), env=cli.env, check=True)
    image_id = image_file.read_text(encoding='utf-8').strip()
    if not IMAGE_ID.fullmatch(image_id):
        raise RuntimeError('Docker did not produce a canonical image ID')
    result = {'image_id': image_id, 'local_tag': tag, 'context': str(context),
              'wheel_sha256': hashlib.sha256((context / 'mendtrace-0.1.0-py3-none-any.whl').read_bytes()).hexdigest(),
              'dockerfile_sha256': hashlib.sha256((context / 'Dockerfile.executor').read_bytes()).hexdigest(),
              'pyproject_sha256': hashlib.sha256((context / 'pyproject.toml').read_bytes()).hexdigest(),
              'note': 'Build only; runtime isolation and worker operation acceptance are separate.'}
    (context / 'build.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    if args.result_file:
        output = checked_path(Path(args.result_file).absolute())
        with output.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, indent=2)
    print(json.dumps(result))


if __name__ == '__main__':
    main()
