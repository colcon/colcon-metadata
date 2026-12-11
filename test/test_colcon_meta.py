# Copyright 2026 Sidiq Moltafet
# Licensed under the Apache License, Version 2.0

import argparse
import os
from types import SimpleNamespace

from colcon_core.location import set_default_config_path
from colcon_core.package_discovery import discover_packages
from colcon_metadata.metadata import metadata_by_name
from colcon_metadata.metadata import metadata_by_path
from colcon_metadata.package_discovery.colcon_meta \
    import ColconMetadataDiscovery
import pytest


@pytest.fixture(autouse=True)
def _clean_metadata(tmp_path):
    set_default_config_path(path=str(tmp_path / 'config'))
    metadata_by_name.clear()
    metadata_by_path.clear()
    yield
    metadata_by_name.clear()
    metadata_by_path.clear()


def _discover(metas, strict=False):
    extension = ColconMetadataDiscovery()
    args = SimpleNamespace(
        ignore_user_meta=True,
        metas=[str(meta) for meta in metas],
        strict_meta=strict)
    return extension.has_parameters(args=args)


def _write(tmp_path, content, name='colcon.meta'):
    path = tmp_path / name
    path.write_text(content)
    return path


def test_strict_meta_argument():
    parser = argparse.ArgumentParser()
    ColconMetadataDiscovery().add_arguments(
        parser=parser, with_default=True)

    assert parser.parse_args([]).strict_meta is False
    assert parser.parse_args(['--strict-meta']).strict_meta is True


def test_invalid_meta_is_skipped_by_default(tmp_path):
    path = _write(tmp_path, 'names:\n\t"package":\n')

    assert _discover([path]) is False
    assert not metadata_by_name


def test_invalid_meta_fails_in_strict_mode(tmp_path):
    # a tab can not start a token in a yaml file, see the reported issue
    path = _write(tmp_path, 'names:\n\t"package":\n')

    with pytest.raises(SystemExit) as info:
        _discover([path], strict=True)

    assert info.value.code == 1
    assert not metadata_by_name


def test_non_dict_meta(tmp_path):
    path = _write(tmp_path, '- just\n- a\n- list\n')

    assert _discover([path]) is False
    with pytest.raises(SystemExit):
        _discover([path], strict=True)


@pytest.mark.parametrize('key', ['names', 'paths'])
def test_invalid_section_fails_in_strict_mode(tmp_path, key):
    path = _write(tmp_path, '%s:\n  - package\n' % key)

    assert _discover([path]) is False
    with pytest.raises(SystemExit):
        _discover([path], strict=True)


def test_empty_and_missing_meta_in_strict_mode(tmp_path):
    empty = _write(tmp_path, '')

    # the default meta path does not have to exist, even in strict mode
    assert _discover(
        [empty, tmp_path / 'missing.meta'], strict=True) is False
    assert not metadata_by_name


def test_valid_meta_in_strict_mode(tmp_path):
    path = _write(
        tmp_path,
        'names:\n'
        '  package:\n'
        '    type: cmake\n'
        'paths:\n'
        '  src/package:\n'
        '    name: package\n')

    assert _discover([path], strict=True) is False
    assert metadata_by_name['package'] == {'type': 'cmake'}
    package_path = os.path.realpath(str(tmp_path / 'src' / 'package'))
    assert metadata_by_path[package_path] == {'name': 'package'}


def test_invalid_meta_in_directory_in_strict_mode(tmp_path):
    _write(tmp_path, 'names: [unclosed\n')

    with pytest.raises(SystemExit):
        _discover([tmp_path], strict=True)


def test_strict_mode_is_not_swallowed_by_discovery(tmp_path):
    # colcon-core logs and skips discovery extensions which raise an
    # exception, strict mode must still fail the whole invocation
    path = _write(tmp_path, 'names:\n\t"package":\n')
    extension = ColconMetadataDiscovery()
    extension.PACKAGE_DISCOVERY_NAME = 'colcon_meta'
    args = SimpleNamespace(
        ignore_user_meta=True, metas=[str(path)], strict_meta=True)

    with pytest.raises(SystemExit) as info:
        discover_packages(
            args, {},
            discovery_extensions={'colcon_meta': extension})

    assert info.value.code == 1
