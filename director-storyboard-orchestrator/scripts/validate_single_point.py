#!/usr/bin/env python3
"""Independent single-point validator; no versions, stages, or Prompt allowed."""
import argparse
import json
from pathlib import Path
import sys
from mini_schema import validate as schema_validate, SchemaError
from snapshot import snapshot_hash

def require(ok, message):
    if not ok: raise ValueError(message)

def protected_sequence(value, fragments):
    """Compare every protected occurrence in source order, not array order."""
    positions=[]
    for fragment in fragments:
        cursor=0
        while True:
            position=(value or '').find(fragment,cursor)
            if position<0:break
            positions.append((position,-len(fragment),fragment))
            cursor=position+len(fragment)
    return [fragment for _,_,fragment in sorted(positions)]

def validate_data(data):
    schema=json.loads((Path(__file__).resolve().parents[1]/'schemas/single_point.schema.json').read_text())
    try:
        schema_validate(data,schema)
    except SchemaError as e:
        raise ValueError('单点 Schema '+str(e))
    require(data['baselineHash']==snapshot_hash(data['baseline']), '单点原稿基线 hash 不匹配')
    baseline,result=data['baseline'],data['result']
    require({k:v for k,v in baseline.items() if k!='items'}=={k:v for k,v in result.items() if k!='items'}, '单点源稿/表头/项目元数据只读')
    ids=[i['id'] for i in baseline['items']]
    require(len(ids)==len(set(ids)) and ids==[i['id'] for i in result['items']], '单点 ID、数量、顺序或删除状态变化')
    require(set(data['scope']).issubset(ids), '单点 scope 包含未知 ID')
    columns=[c['key'] for c in baseline['columns']]
    require(columns and len(columns)==len(set(columns)), '单点表头 key 为空或重复')
    updates={}
    for u in data['updates']:
        key=(u['id'],u['domain'])
        require(u['id'] in data['scope'] and u['domain'] in data['domains'] and key not in updates, '单点专业范围越权/重复')
        require(all(a['kind']!='dialogue_delivery' or u['domain']=='performance' for a in u['attachments']), '台词表达附注仅属于表演；不允许改原台词')
        updates[key]=u
    require(set(updates)=={(sid,d) for sid in data['scope'] for d in data['domains']}, '单点须逐项报告 enriched/unchanged/pending/conflict，不可隐藏未完成项')
    auth={}
    for a in data.get('authorizations',[]):
        key=(a['id'],a['domain']);require(key in updates and key not in auth,'单点替换授权范围无效或重复');auth[key]=a
    used=set()
    for before,after in zip(baseline['items'],result['items']):
        sid=before['id']
        require(set(columns)==set(before['fields']), '单点所有原字段须在主表可见，不允许隐藏字段或伪造空列')
        require({k:v for k,v in before.items() if k!='fields'}=={k:v for k,v in after.items() if k!='fields'}, '单点内部元数据/原文只读：'+sid)
        require(set(before['fields'])==set(after['fields']), '单点不能新增/删除主字段：'+sid)
        if baseline['kind']=='script':require(before==after,'剧本单点只追加专业方案，原文及分段逐字不变')
        for name,old in before['fields'].items():
            require(all(fragment in (old['value'] or '') for fragment in old.get('protectedText', [])), '保护片段不属于原输入：'+sid+'/'+name)
            new=after['fields'][name];key=(sid,name);u=updates.get(key)
            if old['lockMode']=='intent':require('value' in old.get('intent',{}) and old.get('intent',{}).get('constraints'),'输入意图锁缺少真实原值及全部决定')
            adopted=bool(u and data['action']=='enrich' and u['result']=='enriched' and baseline['kind']=='storyboard')
            if not adopted:
                require(new==old, '未选字段/未采用方案/原备注必须逐字及元数据不变：'+sid+'/'+name)
                continue
            require(u['proposal'] is not None and u['proposal'].strip() and u['proposal']!=old['value'], 'enriched 必须实际合并主字段，不以备注冒充完成')
            authorization=auth.get(key)
            if authorization:
                require(authorization['baseValue']==old['value'] and authorization['value']==u['proposal'], '单点替换授权与原稿/结果不一致')
                used.add(key)
            else:
                require(old['lockMode']!='exact','逐字锁只能另注；替换需明确用户授权')
                require(u['preservesIntent'],'改变原决定须明确替换授权，不猜历史')
            expected=dict(old,value=u['proposal'],source='professional')
            if authorization:
                expected['lockMode']='exact';expected.pop('intent',None)
            require(new==expected,'专业来源、锁定或其他元数据越权：'+sid+'/'+name)
            fragments=old.get('protectedText', [])
            require(protected_sequence(new['value'],fragments)==protected_sequence(old['value'],fragments),
                    '混合字段中的原台词/事实不得改写、重排或重复')
            if old.get('intent') and not authorization:
                intent=old['intent']
                require(all(t in new['value'] for t in intent.get('requiredTerms',[])) and all(t not in new['value'] for t in intent.get('forbiddenTerms',[])), '单点人工意图词语护栏未通过')
    require(set(auth)==used,'单点存在未采用/多余替换授权')
    for key,u in updates.items():
        old=next(i for i in baseline['items'] if i['id']==key[0])['fields'].get(key[1])
        require(baseline['kind']=='script' or old is not None, '分镜缺少选中专业字段')
        if data['action']=='advice':require(u['result'] in ('advice','pending','conflict','unchanged'),'advice 不得冒充已采用 enriched')
        if baseline['kind']=='script':require(u['result']!='enriched','剧本不强拆镜/改原字段，方案用 advice/annotation')
        if old and old['status']=='deleted':require(u['result']!='enriched','单点不得恢复删除条目')
    return True

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('path');args=parser.parse_args()
    data=json.load(sys.stdin) if args.path=='-' else json.loads(Path(args.path).read_text())
    try:
        validate_data(data)
    except ValueError as e:
        print('不通过：'+str(e));sys.exit(1)
    print('通过：单点独立契约（不代表专业语义已审定）')
