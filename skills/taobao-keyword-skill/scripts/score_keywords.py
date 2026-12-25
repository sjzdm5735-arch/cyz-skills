"""Transparent lexical intent heuristic, not platform demand or commercial value."""
import re

ALIASES={}
GOAL='识别关键词意图并规划内容与商品信息核查'

def load_profile(industry=None,path=None):
    if path:raise ValueError('当前只支持 general 词面意图规则，不支持自定义评分画像')
    if industry!='general':raise ValueError('当前行业应为 general')
    return {'conversion_goal':GOAL}

def score_keyword(term,profile):
    if re.search('充值|价格|多少钱|优惠|折扣',term):return 8,'词面涉及价格或交易条件；不证明购买意愿或需求规模'
    if re.search('安装|配置|教程|教学|课程|使用|技能',term):return 5,'词面涉及学习或操作；不证明付费意愿'
    if re.search('邀请|积分',term):return 4,'词面涉及权益机制；需核查官方规则'
    return 3,'仅识别到主题或歧义词，需人工判断'
