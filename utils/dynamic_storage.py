# -*- coding: utf-8 -*-
"""Utilities for persisting dynamic data."""

import csv
import os
from contextlib import AbstractContextManager
from dataclasses import asdict
from datetime import datetime
from typing import Optional

from config import BASE_DIR
from db import BiliDynamic, DBOperation
from biliapi import DynamicRecord
from logger import storagelog


class DynamicFileStorage(AbstractContextManager):
    """Persist dynamics into csv files separated by type."""

    header = (
        'dynamic_id',
        'uid',
        'dynamic_type',
        'publish_time',
        'content',
        'like',
        'reply',
        'forward',
        'play',
    )

    def __init__(self, directory: Optional[str] = None, prefix: Optional[str] = None):
        directory = directory or os.path.join(BASE_DIR, 'data')
        if not os.path.exists(directory):
            os.makedirs(directory)

        timestamp = prefix or datetime.now().strftime('%Y%m%d_%H%M%S')
        self._video_path = os.path.join(directory, f'dynamic_video_{timestamp}.csv')
        self._graphic_path = os.path.join(directory, f'dynamic_graphic_{timestamp}.csv')

        self._video_file = open(self._video_path, 'w', encoding='utf-8', newline='')
        self._graphic_file = open(self._graphic_path, 'w', encoding='utf-8', newline='')
        self._video_writer = csv.DictWriter(self._video_file, fieldnames=self.header)
        self._graphic_writer = csv.DictWriter(self._graphic_file, fieldnames=self.header)
        self._video_writer.writeheader()
        self._graphic_writer.writeheader()
        storagelog.info('dynamic file storage initialized at %s', directory)

    def __enter__(self):
        return self

    def write(self, record: DynamicRecord) -> None:
        target = self._video_writer if record.dynamic_type == 'TYPE_AV' else self._graphic_writer
        target.writerow(asdict(record))

    def close(self) -> None:
        if not self._video_file.closed:
            self._video_file.close()
        if not self._graphic_file.closed:
            self._graphic_file.close()
        storagelog.info('dynamic file storage closed: %s , %s', self._video_path, self._graphic_path)

    def __exit__(self, exc_type, exc, exc_tb):
        self.close()


class DynamicDBStorage(AbstractContextManager):
    """Persist dynamics into database using ORM."""

    def __init__(self, session_factory):
        self._session = session_factory()
        storagelog.info('dynamic db storage session opened')

    def __enter__(self):
        return self

    def write(self, record: DynamicRecord) -> None:
        entity = BiliDynamic(
            dynamic_id=record.dynamic_id,
            uid=record.uid,
            dynamic_type=record.dynamic_type,
            publish_time=record.publish_time,
            content=record.content,
            like=record.like,
            reply=record.reply,
            forward=record.forward,
            play=record.play,
        )
        DBOperation.add(entity, self._session)

    def close(self) -> None:
        if self._session:
            self._session.close()
            self._session = None
        storagelog.info('dynamic db storage session closed')

    def __exit__(self, exc_type, exc, exc_tb):
        self.close()

