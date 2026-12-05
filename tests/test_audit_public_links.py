"""Public links remain checked when a clean checkout lives below .local."""
from scripts.check_engineering import public_link_exists


def test_private_parent_does_not_hide_public_repository_link(tmp_path):
    root = tmp_path / '.local' / 'public'
    root.mkdir(parents=True)
    target = root / 'README.md'
    target.write_text('public', encoding='utf-8')
    assert public_link_exists(root, target.resolve())


def test_private_internal_missing_and_escaping_links_are_rejected(tmp_path):
    root = tmp_path / 'repository'
    private = root / '.local' / 'evidence.md'
    private.parent.mkdir(parents=True)
    private.write_text('private', encoding='utf-8')
    outside = tmp_path / 'outside.md'
    outside.write_text('outside', encoding='utf-8')
    for target in (private, outside, root / 'missing.md'):
        assert not public_link_exists(root, target.resolve())
