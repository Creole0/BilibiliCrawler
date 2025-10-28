# -*- coding: utf-8 -*-
"""
数据库初始化，确保所有模型（包含动态数据表）创建完成。
"""
from db import Base, eng, BiliDynamic

Base.metadata.create_all(eng)  # 建立表
print("done!")