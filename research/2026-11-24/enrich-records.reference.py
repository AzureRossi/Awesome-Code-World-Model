"""把人工筛选和一手来源整理为原工程的 schema；不修改分类定义。"""
from pathlib import Path
from copy import deepcopy
import json,re
B=Path(__file__).parent
ROOT=Path('/root/codewm-researched/Awesome-Code-World-Model')
DATE='2026-11-24'
candidates=json.loads((B/'candidates.json').read_text())
selected=json.loads((B/'selected.json').read_text())
catalog=json.loads(Path('/root/codewm-final/Awesome-Code-World-Model/data/papers.json').read_text())
tax=json.loads((ROOT/'data/taxonomy.json').read_text())
tracks={c['id']:c['track'] for c in tax['categories']}
# 与各主类相容的基础值；下面逐项记录不同的机制。未确立的交付方式保留 unknown。
def dim(role,rep,dynamics,feedback,interaction,evaluation,delivery='unknown'):
 return {k:v.split(',') for k,v in zip(['code_role','representation','dynamics','feedback','interaction','evaluation','delivery'],[role,rep,dynamics,feedback,interaction,evaluation,delivery])}
defaults={
'g_hybrid':dim('scene,transition','scene_program,state_program','script','execution','closed_loop','functional,visual'),
'g_rendering':dim('proxy','proxy_video','none','training','offline','visual'),
'g_simulation':dim('solver','physics_program','physics','execution,physical','editable','execution,physical'),
'g_scene':dim('scene','scene_program','none','execution,visual','editable','visual,execution'),
'g_learning':dim('environment','scene_program','unknown','task','closed_loop','functional'),
'u_inverse':dim('hypothesis','scene_program','unknown','visual','editable','visual'),
'u_reasoning':dim('hypothesis,solver','physics_program','physics','physical','offline','reasoning,physical'),
'u_planning':dim('transition,hypothesis','program_model','script','trajectory','action','reasoning,functional'),
'u_verification':dim('verifier','program_model','unknown','execution','offline','reasoning'),
'a_software':dim('environment','state_program','script','execution,task','closed_loop','functional,execution'),
'a_representation':dim('none','video_latents','learned','training','action','visual,physical'),
}
# 格式：id|code_role|representation|dynamics|feedback|interaction|evaluation|delivery。
# 只使用原 taxonomy 枚举；这些是已有详情字段，不另建 README 分类。
rows='''code-world-model-2|proxy|proxy_video|none|training|offline,action|visual,latency|streaming
eidetic-cwm|scene,proxy|scene_program,proxy_video,neural_material|hybrid|visual,training|action|visual|streaming
zing-1|scene,transition,proxy|scene_program,state_program,proxy_video|hybrid|visual,execution,training|closed_loop,editable|visual,functional,latency|streaming
context-renderer|proxy|proxy_video,video_latents|none|training|action|visual|streaming
gamewm|transition,proxy|state_program,proxy_video|hybrid|training|closed_loop|functional,visual|unknown
mave|scene,hypothesis|scene_program|script|visual,execution,trajectory|editable|visual|unknown
telephysica|scene,solver,hypothesis|scene_program,physics_program|physics|visual,physical|editable,action|visual,physical|unknown
bwm-forge|scene,proxy|scene_program,proxy_video|script|execution,visual|editable,offline|visual|unknown
worlddraft|proxy,verifier|proxy_video,scene_program|script|none|offline|visual|unknown
vibeprevisbench|scene,verifier|scene_program|script|execution,visual|offline|execution,visual|unknown
cocode-world|scene,proxy|scene_program,proxy_video|hybrid|training|action|visual|unknown
spatial-harness|hypothesis,solver|scene_program,physics_program|physics|visual,physical|offline|reasoning|unknown
video-coder|scene,proxy|scene_program,proxy_video|script|execution,visual,training|offline|execution,visual|unknown
playgen2|none|state_program|learned|training|action,editable|visual,functional,latency|streaming
rfw-a|scene|scene_program,physics_program|physics|execution,physical|editable|visual,physical|unknown
cineu|scene,proxy|scene_program|script|execution,visual|editable|visual|unknown
physevolve|environment,solver|physics_program|physics|physical,task|closed_loop|reasoning|unknown
boxworld|transition,proxy|state_program,proxy_video|hybrid|execution,training|closed_loop|visual,functional|streaming
tempo-zero|environment,transition|state_program,scene_program|script|execution,task|closed_loop|reasoning|unknown
worldmirror|scene,hypothesis|scene_program,physics_program|physics|visual,trajectory|editable,action|visual,functional|unknown
anygamerenderer|proxy|proxy_video|none|training|offline|visual|unknown
spatial-zero|environment,scene,verifier|scene_program|none|execution,task|offline|reasoning|unknown
sceneanything|scene,hypothesis|scene_program|none|visual,execution|editable|visual|unknown
gta-scene|scene|scene_program|script|visual|editable|visual|unknown
aspire|hypothesis,solver|physics_program|physics|trajectory,physical|offline|physical,reasoning|unknown
holidayfactory|scene,solver,environment|scene_program,physics_program|physics|execution,physical,task|closed_loop|functional,physical|unknown
blenderforge|scene|scene_program|none|execution,visual,training|editable|visual,functional|unknown
dycraft|scene|scene_program|script|visual,execution|editable|visual|unknown
ruleforge|hypothesis,scene|program_model,scene_program|script|execution,training|offline|reasoning,visual|unknown
3dcodeedit|scene,verifier|scene_program|none|execution,visual|editable|visual,functional|unknown
scintbench|scene,verifier|scene_program,physics_program|physics|physical,task|action|physical,functional|unknown
filmflow|scene,proxy|scene_program|script|visual|editable,offline|visual|unknown
industrialcad-1400|scene,verifier|scene_program|none|execution|offline|execution,visual|unknown
scenebloom|scene,environment|scene_program|physics|visual,physical,task|closed_loop|functional,visual|unknown
wedge|scene,environment|scene_program|physics|task|closed_loop|functional|unknown
trinity|environment|state_program|unknown|task|closed_loop|functional|unknown
fliptest|none,verifier|video_latents|learned|none|offline|physical,reasoning|unknown
cwm-topology-reach|verifier|program_model|script|trajectory|offline|reasoning|unknown
cwm-omitted-mode|verifier|program_model|script|trajectory|offline|reasoning|unknown
cwm-play-adequacy|verifier|program_model|script|trajectory,task|action|functional,reasoning|unknown
world-time-compute|environment,transition,verifier|state_program|script|execution,training|offline|reasoning|unknown
sceneevolve|scene,hypothesis|scene_program|none|execution,visual|editable|visual|unknown
sceneruler|hypothesis,solver|scene_program,physics_program|physics|trajectory,physical|offline|reasoning,physical|unknown
worldruler|transition,proxy|state_program,proxy_video|hybrid|training|closed_loop,editable|functional,visual|unknown
gradient-aware-cfd|hypothesis,solver|physics_program|physics|training,physical|offline|physical|unknown
sage-dynamics|hypothesis|physics_program|physics|trajectory|offline|physical,reasoning|unknown
fight-world-model|transition,proxy|state_program,proxy_video|hybrid|training|closed_loop,editable|functional,visual|unknown
wizard|transition,proxy|state_program,proxy_video|hybrid|training|closed_loop,editable|visual,latency|streaming
state-world-models|transition,proxy|state_program,proxy_video|script|execution|action|functional,visual|unknown
jev-rsi|hypothesis,transition|program_model|script|execution,task,trajectory|action|functional,latency|unknown
algebraic-world-model|hypothesis,transition,verifier|program_model|script|execution,trajectory|action|reasoning,functional|unknown
rvpa|hypothesis,transition|program_model,scene_program|script|visual,execution|action|functional|unknown
llm-idea|hypothesis,verifier|physics_program|physics|physical,trajectory|offline|reasoning,physical|unknown
memento-3|hypothesis,transition|language,program_model|script|trajectory,task|action|functional,reasoning|unknown
kepler|hypothesis,transition,verifier|program_model|script|trajectory,task|action|functional|unknown
playcraft|scene,transition,environment|scene_program,state_program|script|visual,task|closed_loop|functional|unknown
oceancoder|solver|physics_program|physics|execution,physical,training|editable|execution,physical|unknown
morphtwin|hypothesis,solver|physics_program,neural_material|physics|trajectory,physical|editable,action|physical,visual|unknown
prio|none|neural_material|physics|training|action|physical,latency|unknown
coda-davinci|scene,solver,proxy|scene_program,physics_program,proxy_video|hybrid|execution,visual|editable,offline|visual|unknown
vol-agent|scene,proxy|scene_program,proxy_video|script|execution,visual|editable,offline|visual,functional|unknown
rfw-s|scene,solver|scene_program,physics_program|physics|physical|editable,action|physical,visual|unknown
embedgym|environment,transition,verifier|state_program,execution_trace|script|execution|closed_loop|functional|unknown
pneugen|scene,solver|scene_program,physics_program|physics|execution,physical,task|editable|physical,functional|unknown
softpat3d|scene,solver|scene_program,physics_program|physics|physical,visual|editable|physical,visual|unknown
simulean|solver|state_program|script|execution|editable|functional,execution|unknown
world-audit|verifier|scene_program|unknown|task|closed_loop|functional|unknown
hvac-validation|verifier|physics_program|physics|execution,physical|offline|physical,execution|unknown
movie2game-bench|scene,transition,verifier|state_program,scene_program|script|task,visual|closed_loop|functional,visual|unknown
3d-gamedev-arena|scene,transition,verifier|state_program,scene_program|script|execution,task|closed_loop|functional,visual|unknown
solver2system|verifier,hypothesis|physics_program|physics|execution,physical|offline|reasoning,physical|unknown
posg-world-evaluation|transition,hypothesis,verifier|program_model|script|execution|offline|execution,reasoning|unknown
frontier3dbench|scene,transition,verifier|scene_program,state_program|script|execution,visual|editable,action|visual,functional|unknown
octave|scene,transition,verifier|scene_program,state_program|script|none|offline|functional|unknown
sceneagent-real2sim|scene,hypothesis|scene_program,physics_program|physics|visual,physical|editable,action|physical,functional|unknown
vetr|scene,verifier|scene_program|none|execution,visual|editable|visual|unknown
usdcraft|scene,hypothesis|scene_program,physics_program|physics|visual,physical|editable|visual,physical|unknown
envdreamer|scene,environment|scene_program,state_program|physics|execution,task|closed_loop|functional|unknown
robochemgym|environment,solver|scene_program,physics_program|physics|execution,task|closed_loop|functional|unknown
worldsketch|hypothesis,transition|scene_program,program_model|script|execution,trajectory|closed_loop|functional|unknown
dr-wm|none|physics_program,video_latents|hybrid|trajectory,training|action|physical,visual|unknown
d-world|hypothesis,solver|scene_program,physics_program|physics|trajectory,task|closed_loop|physical,functional|unknown
physopsd|proxy,solver|physics_program,proxy_video|physics|physical,training|offline|visual,physical|unknown
script2play|environment,transition|scene_program,state_program|script|execution,training|closed_loop|functional|unknown
game2player|environment,transition|scene_program,state_program|script|execution,task,training|closed_loop|functional|unknown
simaudit|verifier|physics_program|physics|execution,task|closed_loop|functional|unknown
ego2world|transition,hypothesis|state_program,program_model|script|execution|action|functional,reasoning|unknown
prowbench|proxy,verifier|scene_program,proxy_video|script|none|offline|visual|unknown
robobuilder|scene,solver,environment|scene_program,physics_program|physics|physical,task,visual|closed_loop,editable|physical,functional|unknown
codecap-bench|scene,hypothesis,verifier|scene_program|script|visual|offline|visual,reasoning|unknown
codereel|scene|scene_program|script|execution|offline|latency,visual|unknown'''
overrides={}
for line in rows.splitlines():
 parts=line.split('|');overrides[parts[0]]=dim(*parts[1:])
overrides['gtagym']=dim('environment,verifier','scene_program,state_program','script','task','closed_loop','functional')
# 横向关联仅复用原类别。
cross={
'eidetic-cwm':['g_rendering'],'zing-1':['g_rendering'],'gamewm':['g_rendering'],'telephysica':['g_simulation','g_rendering'],'bwm-forge':['g_scene'],'cocode-world':['g_rendering'],'video-coder':['g_scene'],'vibeprevisbench':['g_rendering'],'rfw-a':['g_simulation'],'physevolve':['u_reasoning'],'boxworld':['g_rendering'],'worldmirror':['g_learning'],'spatial-zero':['u_reasoning'],'holidayfactory':['g_learning'],'dycraft':['g_rendering'],'scintbench':['g_simulation'],'filmflow':['g_rendering'],'scenebloom':['g_scene'],'worldruler':['g_rendering'],'fight-world-model':['g_rendering'],'wizard':['g_rendering'],'state-world-models':['g_rendering'],'algebraic-world-model':['u_verification'],'coda-davinci':['g_simulation'],'morphtwin':['g_simulation'],'rfw-s':['g_simulation'],'pneugen':['g_scene'],'softpat3d':['g_simulation'],'sceneagent-real2sim':['g_learning'],'usdcraft':['g_scene'],'physopsd':['g_simulation'],'simaudit':['g_learning'],'robobuilder':['g_learning']}
# 基础设施索引仍沿用已有三类，基准配置由独立的人工记录补齐。
infra={
'd_streaming':'code-world-model-2 eidetic-cwm zing-1 context-renderer boxworld wizard',
'd_corpora':'video-coder rfw-a context-renderer world-time-compute rfw-s envdreamer davinci-tool wildawm game2player solver2system',
'd_harnesses':'bwm-forge spatial-harness gym-anything blenderforge chatatom simulean llm-idea kepler vetr coda-davinci codereel'
}
# 仓库已读取到具体执行/安装说明；不代表已本地复现论文。
code_repos='''CYWang735/Video-Coder JaviMaligno/code-world-models MSR-Orchard/WildAWM MajorDavidZhang/PlayGen-2 Tinaliu0123/scenebloom YutongLi2024/Spatial-Zero quome-cloud/openworld inclusionAI/CodeWorldModel AIGeeksGroup/Code2Games AlayaLab/AnyGameRenderer AlayaLab/PROWBench Cveinnt/kepler GaganaMD/world-model-suite KevinHuge/WorldDraft Lcixs/BWM-Forge LuoXueling/MechFoundry MassLab-SII/Davinci-Tool RohanS14/solver2system Suraskey/llm-idea Tencent/Game-Creation-Agents Zhangyr2022/StateWorldModel aiming-lab/WebHarbor china-qijizhifeng/Web-Anything game2player/Game2Player ghadinehme/RoboBuilder gym-anything/robotics jefftan969/dycraft mirage-scidac/chatatom rezona-ai/octave-bench simulean/SimuLean usail-hkust/JevRSI vibeprevisbench/vibeprevisbench xt4d/PlayCraft yelonhu/PhysEvolve Alchemist-Jo/tempo-zero-code haoyu-agent/SceneEvolve_Code zhangyuejoslin/WEDGE'''.split()
code_urls={'https://github.com/'+s for s in code_repos}
notes={
'gtagym':'Official code implements browser reconstructions of GTA V-derived tasks, fixed task templates and evaluation runners. Native GTA V transfer is evaluated separately with human video verification. HF dataset URL is confirmed via official README only.',
'code-world-model-2':'Official repository documents released inference code and links weights; training code and training data are not released. Hugging Face download was not independently checked.',
'mave':'The code/eval directory contains public evaluation scripts; method pipeline/agents remain coming soon. Top-level release checklist is inconsistent. Film media requires gated access; data downloads were not checked.',
'spatial-harness':'Repository is a paper/code announcement, not a released implementation.',
'worldruler':'Official release checklist leaves inference code, dataset and model weights pending.',
'cocode-world':'Repository content is temporarily offline for review; retained as a project reference.',
'physopsd':'Project and paper are available; training/inference code is pending approval and weights are not included.',
'fight-world-model':'Official checklist leaves inference code and weights pending.',
'worldstream':'Official repository says Coming soon; the formal arXiv paper is now available.',
'blenderforge':'Official release checklist lists the evaluation code, Blender sandbox, training code, data and weights as unreleased.',
'coda-davinci':'The umbrella README has a stale Coming soon heading, but Coda-DaVinci contains a package, source, tests and installation instructions.',
'game2player':'Code is documented with installation/use instructions; dataset is announced as coming soon.',
'prowbench':'Evaluation/data utilities are released; world-generation pipeline is still pending.',
'davinci-tool':'Pipeline code is available; full environments are not released. README lists 15,166 public trajectories, while the paper reports 30,395 collected trajectories.',
'rfw-s':'Paper reports 83,365 assets; project-page metadata advertises 100,000. The summary retains the paper count.',
'kepler':'Official README limits score claims to public-development/final replay segments, not official first-exposure evaluation.',
}
leads=json.loads((B/'resource-leads.json').read_text())
logs={x['url']:x for f in ['all-resources-log.json','final-resources-log.json'] for x in json.loads((B/f).read_text())}
extra={
'2610.32433':('https://github.com/Alchemist-Jo/tempo-zero-code','https://alchemist-jo.github.io/tempo-zero/'),
'2610.37046':('https://github.com/haoyu-agent/SceneEvolve_Code','https://haoyu-agent.github.io/SceneEvolve'),
'2611.10768':('https://github.com/SenseTime-FVG/BlenderFORGE','https://sensetime-fvg.github.io/BlenderFORGE/'),
'2610.19420':('https://github.com/zhangyuejoslin/WEDGE','https://zhangyuejoslin.github.io/WEDGE/'),
'2610.11322':('https://nvlabs.github.io/USDCraft/v1/','https://xingyoujun.github.io/usdcraft/')}
for aid,(u,p) in extra.items():leads.setdefault(aid,[]).append(dict(url=u,provenance=p,type='primary_link'))
# 末轮明确核对的子目录，不把共享仓库其他项目误算为本方法代码。
manual_resources={
'mave':[('code','https://github.com/yfChang-cv/MAVE/tree/main/code/eval','https://github.com/yfChang-cv/MAVE/blob/main/code/README.md')],
'coda-davinci':[('code','https://github.com/FrankYang-17/Coda/tree/main/Coda-DaVinci','https://github.com/FrankYang-17/Coda/blob/main/Coda-DaVinci/README.md')],
'codecap-bench':[('code','https://github.com/FrankYang-17/Coda/tree/main/CodeCap-Bench','https://github.com/FrankYang-17/Coda/blob/main/CodeCap-Bench/README.md')],
'gtagym':[('code','https://github.com/ljbro/GTAGym','https://github.com/ljbro/GTAGym'),('data','https://huggingface.co/datasets/OpenMOSS-Team/GTAVBench','https://github.com/ljbro/GTAGym')],
'code-world-model-2':[('weights','https://huggingface.co/inclusionAI/invoker-render-1.0','https://github.com/inclusionAI/CodeWorldModel')]
}
# 二手清单仅作发现；无论文 ID 的页面已通过官方标题/作者/方法说明确认。
secondary_identity={'https://ephemeral6.github.io/awm-site/','https://github.com/Suraskey/llm-idea','https://github.com/Cveinnt/kepler','https://github.com/mirage-scidac/chatatom','https://github.com/xt4d/PlayCraft','https://sjijs.github.io/RFW-S_website/','https://embedgym.github.io/','https://github.com/RohanS14/solver2system','https://github.com/gym-anything/robotics','https://github.com/IApple233/CoCode-World','https://krennic999.github.io/WorldStream/'}
skip_urls={'https://flip-test.github.io/','https://xingyoujun.github.io/usdcraft/'}
def resources(s):
 aid=s['arxiv'];paper='https://arxiv.org/abs/'+aid;out=[dict(kind='paper',url=paper,provenance=paper)];seen=set()
 for x in leads.get(aid,[]):
  u=x['url'];key=u.rstrip('/')
  if key in seen or u in skip_urls:continue
  l=logs.get(u,{})
  if l.get('status')!=200 or not l.get('file'):continue
  body=(B/l['file']).read_text()
  if x['type']!='primary_link' and aid not in body and u not in secondary_identity:continue
  seen.add(key);kind='code' if key in code_urls else 'project'
  provenance=x['provenance'] if x['type']=='primary_link' else u
  out.append(dict(kind=kind,url=u,provenance=provenance))
 for kind,u,p in manual_resources.get(s['id'],[]):out.append(dict(kind=kind,url=u,provenance=p))
 return out
bench=json.loads((B/'benchmarks.json').read_text()) if (B/'benchmarks.json').exists() else {}
for s in selected:
 m=candidates[s['arxiv']];p={k:deepcopy(m[k]) for k in ['arxiv','title','authors','published','updated','abstract']};p.update({k:s[k] for k in ['id','short_title','category','summary']})
 p.update(track=tracks[s['category']],scope='adjacent' if s['category'].startswith('a_') else 'core',dimensions=deepcopy(overrides.get(s['id'],defaults[s['category']])),type='preprint',date_basis='arxiv_first_submission',resources=resources(s),verification=dict(status='verified',basis='primary_abstract',checked=DATE,source='https://arxiv.org/abs/'+s['arxiv']),cross_categories=cross.get(s['id'],[]),added=DATE,classic=False,classic_note='',collections=[],benchmarks=[])
 p['dimensions']['domain']=s['domain'].split(',')
 if s['id'] in ['code-world-model-2','vol-agent','jev-rsi','gta-scene']:
  p['verification'].update(basis='full_text',reading_scope='Abstract and selected method/evaluation sections; not a full-paper audit.')
 if s['id']=='vol-agent':p['summary']='Uses a compiled video-orchestration language, reusable production skills and structural memory to coordinate film generation and local revisions; optionally builds Blender clay scenes, motion and cameras as video conditions.'
 if s['id']=='code-world-model-2':p['performance_note']='The paper evaluates 140 held-out sequences of 6.58–20 seconds. Thirty-minute racing is a long-form demonstration, not the length of every benchmark sample. The official demo uses a reference-guided quality strategy not enabled in the default service; 6 FPS GIF playback is not inference throughput.'
 for group,ids in infra.items():
  if s['id'] in ids.split():p['collections'].append(group)
 if s['id'] in bench:
  for b in bench[s['id']]:
   b=deepcopy(b);group=b.pop('collection');p['collections'].append(group) if group not in p['collections'] else None;b['source']='https://arxiv.org/abs/'+s['arxiv'];p['benchmarks'].append(b)
 urls=[r['url'] for r in p['resources'] if r['kind']!='paper']
 p['resource_status']=dict(status='available' if urls else 'not_found',checked=DATE,evidence=urls,basis=notes.get(s['id'],'Official resources checked against primary abstract/project/repository. No code execution or independent reproduction. No linked resource means none confirmed in this pass, not proof that none exists.'))
 catalog['papers'].append(p)
# 原 WorldStream 记录升级为正式论文，保持 ID 与原有分类。
p=next(p for p in catalog['papers'] if p['id']=='worldstream');m=candidates['2610.28827']
p.update({k:m[k] for k in ['arxiv','title','authors','published','updated','abstract']});p.update(type='preprint',date_basis='arxiv_first_submission',verification=dict(status='verified',basis='official_project',checked=DATE,source='https://arxiv.org/abs/2610.28827'),resources=resources(dict(arxiv='2610.28827',id='worldstream')))
p['resource_status']=dict(status='available',checked=DATE,evidence=[r['url'] for r in p['resources'] if r['kind']!='paper'],basis=notes['worldstream'])
# 用户点名的 Spoken World 是官方开源项目，未找到对应论文或可靠首发日期。
u='https://github.com/ryannli/spoken-world'
d=dim('scene,transition,proxy','scene_program,state_program','script','execution','closed_loop,editable','functional,visual');d['domain']=['general','games','video']
catalog['papers'].append(dict(arxiv=None,title='Spoken World',authors=[],published=None,updated=None,abstract='The official project describes a browser-based Three.js world edited through spoken commands, procedural code generation and local persistent storage. It includes camera direction, clip recording and optional video-model transformation. No corresponding research paper was confirmed in this review.',id='spoken-world',short_title='Spoken World',track='generation',category='g_hybrid',scope='core',dimensions=d,summary='Edits a persistent browser-based Three.js world through speech and generated code, with camera direction, recording and optional video-model transformation. An open-source project; the README states local-only world storage and clips up to ten seconds.',type='project',date_basis='unknown',resources=[dict(kind='code',url=u,provenance=u)],verification=dict(status='verified',basis='official_project',checked=DATE,source=u),cross_categories=['g_scene','g_rendering'],added=DATE,classic=False,classic_note='',resource_status=dict(status='available',checked=DATE,evidence=[u],basis='Official README documents source, local execution, architecture and limitations. First public release date and a research-paper identity were not established; repository creation is not treated as publication.'),collections=['d_harnesses'],benchmarks=[]))
# 3DCodeVerse 已存在；复核论文元数据，更新官方数据入口，不重复收录。
p=next(p for p in catalog['papers'] if p['id']=='3dcodeverse')
m=candidates['2610.22341'];p.update({k:m[k] for k in ['title','authors','published','updated','abstract']})
p['verification']=dict(status='verified',basis='official_project',checked=DATE,source='https://github.com/gaoypeng/3dcodeverse')
for r in p['resources']:
 if r['kind']=='data':r.update(url='https://huggingface.co/datasets/3dcodeverse/3dcodeverse-2m',provenance='https://github.com/gaoypeng/3dcodeverse')
p['resources'].append(dict(kind='data',url='https://huggingface.co/datasets/3dcodeverse/3dcodeverse-awesome-showcase',provenance='https://github.com/gaoypeng/3dcodeverse'))
p['resource_status']=dict(status='available',checked=DATE,evidence=[r['url'] for r in p['resources'] if r['kind']!='paper'],basis='Rechecked official README/project: corrected the 3DCodeVerse-2M dataset namespace and linked the executable showcase with agent logs. HF URLs are verified as official references, not downloaded.')

catalog['curated_at']=DATE
catalog['description']='Manually curated from primary abstracts and official resources, with selected full-text sections. Per-record review dates and evidence are preserved. No independent reproductions; null first-release dates remain unresolved.'
(ROOT/'data/papers.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
print('TOTAL',len(catalog['papers']),'ADDED',len(selected),'BENCHMARKS',sum(len(p['benchmarks']) for p in catalog['papers']))
