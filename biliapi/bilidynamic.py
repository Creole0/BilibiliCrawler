# -*- coding: utf-8 -*-
"""Bilibili dynamic feed api"""

import json
import random
from dataclasses import dataclass
from typing import Dict, Generator, Optional

import requests

from config import get_user_agents
from logger import dynamiclog

from .support import get_timestamp


API_URL = 'https://api.bilibili.com/x/polymer/web-dynamic/v1/feed/space'


@dataclass
class DynamicRecord:
    """Normalized dynamic information."""

    dynamic_id: str
    uid: str
    dynamic_type: str
    publish_time: int
    content: str
    like: int
    reply: int
    forward: int
    play: int


class BiliDynamic:
    """Fetch and parse user dynamic feed from Bilibili."""

    @staticmethod
    def _build_headers() -> Dict[str, str]:
        uas = get_user_agents()
        return {'User-Agent': random.choice(uas)}

    @classmethod
    def _request_feed(cls, uid: int, offset: Optional[str] = None) -> Optional[Dict]:
        timestamp_ms = get_timestamp()
        params = {
            'host_mid': str(uid),
            'timezone_offset': '-480',
            '_': str(timestamp_ms),
        }
        if offset:
            params['offset'] = offset

        headers = cls._build_headers()
        try:
            response = requests.get(API_URL, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            payload = json.loads(response.text)
        except Exception as exc:  # pragma: no cover - network error
            dynamiclog.error('uid(%s) request error: %s', uid, exc)
            return None

        if payload.get('code') != 0:
            dynamiclog.error('uid(%s) api returned error code: %s', uid, payload.get('code'))
            return None

        return payload.get('data')

    @staticmethod
    def _safe_stat_value(stat_block: Dict, key: str) -> int:
        value = stat_block.get(key, 0)
        if isinstance(value, dict):
            return int(value.get('count', 0))
        if value is None:
            return 0
        try:
            return int(value)
        except (TypeError, ValueError):
            return 0

    @classmethod
    def _parse_item(cls, uid: int, item: Dict) -> Optional[DynamicRecord]:
        modules = item.get('modules') or {}
        major = modules.get('module_dynamic', {}).get('major') or {}
        dynamic_type = major.get('type') or ''
        if not dynamic_type:
            return None

        dynamic_id = item.get('id_str') or str(item.get('id', ''))
        if not dynamic_id:
            return None

        publish_time = modules.get('module_author', {}).get('pub_ts') or 0

        module_stat = modules.get('module_stat', {})
        like = cls._safe_stat_value(module_stat, 'like')
        reply = cls._safe_stat_value(module_stat, 'reply')
        forward = cls._safe_stat_value(module_stat, 'forward') or cls._safe_stat_value(module_stat, 'repost')

        content = ''
        play = 0

        # TYPE_AV / MAJOR_TYPE_ARCHIVE represent video dynamics
        if dynamic_type in ('TYPE_AV', 'MAJOR_TYPE_ARCHIVE'):
            archive = major.get('archive', {})
            content = archive.get('title') or ''
            stat = archive.get('stat', {})
            play = cls._safe_stat_value(stat, 'view')
            dynamic_type = 'TYPE_AV'
        else:
            draw = major.get('draw') or major.get('article') or {}
            if isinstance(draw, dict):
                content = draw.get('title') or draw.get('summary', {}).get('text', '') or ''
                play = cls._safe_stat_value(draw, 'play')
            else:
                content = ''
            dynamic_type = 'TYPE_DRAW'

        if not content:
            desc = modules.get('module_dynamic', {}).get('desc', {})
            content = desc.get('text', '')

        return DynamicRecord(
            dynamic_id=dynamic_id,
            uid=str(uid),
            dynamic_type=dynamic_type,
            publish_time=int(publish_time or 0),
            content=content or '',
            like=like,
            reply=reply,
            forward=forward,
            play=play,
        )

    @classmethod
    def iter_user_dynamics(cls, uid: int) -> Generator[DynamicRecord, None, None]:
        """Yield dynamic records for the given user."""

        offset: Optional[str] = None
        page = 1
        while True:
            data = cls._request_feed(uid, offset)
            if not data:
                break

            items = data.get('items') or []
            dynamiclog.info('uid(%s) fetched page %s with %s items', uid, page, len(items))
            for item in items:
                record = cls._parse_item(uid, item)
                if record:
                    yield record

            has_more = data.get('has_more')
            if not has_more:
                break

            offset = data.get('offset')
            if not offset:
                break

            page += 1

