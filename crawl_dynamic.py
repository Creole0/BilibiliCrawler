# -*- coding: utf-8 -*-
"""Entry script for crawling user dynamics."""

import sys
from contextlib import contextmanager
from typing import List

from biliapi import BiliDynamic
from db import Session
from logger import crawlerlog, dynamiclog
from utils import DynamicDBStorage, DynamicFileStorage


@contextmanager
def get_storage(mode: str):
    if mode == 'file':
        storage = DynamicFileStorage()
    elif mode == 'db':
        storage = DynamicDBStorage(Session)
    else:
        raise ValueError('unsupported mode: {}'.format(mode))

    try:
        yield storage
    finally:
        storage.close()


def crawl_user_dynamic(uid: int, storage) -> None:
    for record in BiliDynamic.iter_user_dynamics(uid):
        storage.write(record)
    dynamiclog.info('uid(%s) crawl completed', uid)


def main(args: List[str]) -> None:
    if len(args) < 2:
        print('Usage: python crawl_dynamic.py <mode:file|db> <uid1> [uid2 ...]')
        return

    mode = args[0]
    uids = args[1:]

    if mode not in ('file', 'db'):
        print('mode must be file or db')
        return

    with get_storage(mode) as storage:
        for uid in uids:
            crawlerlog.info('start crawling dynamic for uid %s', uid)
            try:
                crawl_user_dynamic(int(uid), storage)
            except Exception as exc:  # pragma: no cover - runtime safety
                crawlerlog.error('uid(%s) crawl failed: %s', uid, exc)
            crawlerlog.info('finish crawling dynamic for uid %s', uid)


if __name__ == '__main__':
    main(sys.argv[1:])
