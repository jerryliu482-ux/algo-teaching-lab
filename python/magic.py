import json,ast
from dataclasses import dataclass
from math import inf
import ast, time, sys

GESTURES = ('fist','open_palm','victory','thumb_up','thumb_down')
NAMES = ('蓄能','火球','冰冻','治愈','防御')
HANDS = ('握拳','张开手掌','剪刀手','拇指向上','拇指向下')
SKILLS = ('charge','fireball','ice','heal','shield')
CALLS = ('charge_energy','cast_fireball','cast_ice','heal','shield')
COST = (0,20,30,40,35)
CD = (0,.6,2,5,6)
WAVES = ((0,0,1,0),(0,1,2,1,0),(2,1,0,2,1,2))

class Gate:
    def __init__(self):
        self.last=self.stable='neutral'
        self.since=0
        self.used=False
    def feed(self,g,c,t,limit=.65):
        if g not in GESTURES or c<limit:g='neutral'
        if g!=self.last:self.since=t;self.last=g
        if t-self.since>=.18 and g!=self.stable:
            self.stable=g;self.used=False
        return g if g==self.stable else 'neutral'

@dataclass
class Enemy:
    kind:int
    x:float=1
    frozen:float=0
    def __post_init__(self):
        self.hp=self.full=(50,30,100)[self.kind]
        self.attack=(5,4,7)[self.kind]

@dataclass
class Bolt:
    origin:float
    damage:int
    remaining:float=2.0

class Magic:
    def __init__(self,e,g,c):
        self.hp,self.mana,self.score,self.wave=e.hp,e.mana,e.score,e.wave
        self.enemy_count=len(e.enemies)
        self._incoming=bool(e.bolts)
        self._ready={s:e.cd[i]<=0 for i,s in enumerate(SKILLS)}
        self._g,self._c=g,c
        self.action=None
    def get_gesture(self):return self._g
    def get_confidence(self):return self._c
    def incoming_attack(self):return self._incoming
    def ready(self,s):return self._ready[s]
    def charge_energy(self):self.action=0
    def cast_fireball(self):self.action=1
    def cast_ice(self):self.action=2
    def heal(self):self.action=3
    def shield(self):self.action=4

def compile_rule(code):
    if len(code)>5000:raise ValueError('规则过长，请精简')
    tree=ast.parse(code)
    if len(tree.body)!=1 or not isinstance(tree.body[0],ast.FunctionDef) or tree.body[0].name!='update':
        raise ValueError('请保留 def update(magic):')
    fields={'mana','hp','score','wave','enemy_count','incoming_attack','get_gesture','get_confidence','ready',*CALLS}
    for n in ast.walk(tree):
        if isinstance(n,(ast.For,ast.While)):raise ValueError('检测到循环，已拦截卡死风险。每帧会自动调用 update')
        if not isinstance(n,(ast.Module,ast.FunctionDef,ast.arguments,ast.arg,ast.Name,ast.Attribute,ast.If,ast.Expr,ast.Call,ast.Assign,ast.Compare,ast.BoolOp,ast.UnaryOp,ast.Not,ast.Constant,ast.Load,ast.Store,ast.Return,ast.Pass,ast.cmpop,ast.And,ast.Or,ast.USub)):
            raise ValueError('请使用赋值、条件判断和技能调用')
        if isinstance(n,ast.Attribute) and (isinstance(n.ctx,ast.Store) or n.attr not in fields):raise ValueError(f'第{n.lineno}行：请核对技能或只读状态 {n.attr}')
        if isinstance(n,ast.Call) and not isinstance(n.func,ast.Attribute):raise ValueError('请使用 magic. 调用技能')
        if isinstance(n,ast.Name) and n.id=='____':raise ValueError(f'第{n.lineno}行：还有空格未填')
    scope={'__builtins__':{}}
    exec(compile(tree,'student_rules.py','exec'),scope)
    return scope['update']

def decide(rule,e,g,c):
    m=Magic(e,g,c)
    start=time.perf_counter()
    rule(m)
    if time.perf_counter()-start>.05:raise TimeoutError('运行超时，请简化规则')
    return m.action

class Game:
    def __init__(self,practice=True,training=False):
        self.training=practice and training
        self.bolts=[];self.feedback=[]
        self.practice=practice
        self.hp=75 if practice else 100
        self.mana=80
        self.score=0; self.wave=1; self.spawn=1; self.wait=3.8
        self.enemies=[Enemy(0,.73)] if practice else [Enemy(0,.94)]
        self.cd=[0]*5;self.guard=0;self.time=0
        self.shots=[];self.effects=[];self.end=''
        self.gate=Gate();self.g='neutral';self.action=None
        self.msg='请做出手势';self.hold=0;self.charging=False
    def hit(self,amount,projectile=False):
        if projectile and self.guard>0:
            self.feedback.append(('格挡',self.time,4))
            self.effects.append((0,4,self.time))
            self.note('护盾已拦截魔法弹')
            return
        self.hp=max(0,self.hp-amount)
        self.feedback.append((f'-{amount}',self.time,1))
        self.effects.append((0,1,self.time))
        if self.hp==0:self.end='水晶破碎'
    def note(self,msg):
        self.msg=msg;self.hold=1.1
    def tick(self,dt,raw,c,rule,limit=.65):
        if self.end:return
        self.time+=dt;self.hold-=dt
        self.feedback=[f for f in self.feedback if self.time-f[1]<1.1]
        self.guard=max(0,self.guard-dt)
        self.cd=[max(0,v-dt) for v in self.cd]
        self.g=g=self.gate.feed(raw,c,self.time,limit)
        self.charging=False
        self.action=decide(rule,self,g,c) if g!='neutral' else None
        i=self.action
        if i is None:
            if self.hold<=0:self.msg='规则未放行' if g!='neutral' else '未识别有效手势' if raw=='neutral' else '置信度不足' if c<limit else '正在确认手势'
        elif i==0:
            self.mana=min(100,self.mana+20*dt);self.charging=True
            self.note('法力已满' if self.mana==100 else '正在蓄能')
        elif not self.gate.used:
            self.gate.used=True
            if self.mana<COST[i]:self.note('法力不足，请握拳蓄能')
            elif self.cd[i]>0:self.note('冷却中，请松手后重试')
            elif i in (1,2) and not self.enemies:self.note('没有目标，请稍后重试')
            elif i==3 and self.hp==100:self.note('水晶生命已满')
            else:
                self.mana-=COST[i];self.cd[i]=CD[i];self.note('已释放'+NAMES[i]+'术')
                if i in (1,2):self.shots.append([i,0,min(self.enemies,key=lambda q:q.x)])
                elif i==3:
                    self.feedback.append(('+'+str(min(20,100-self.hp)),self.time,3))
                    self.hp=min(100,self.hp+20)
                else:self.guard=3
                self.effects.append((0,i,self.time))
        elif self.hold<=0:self.msg='松手或换手势再施法'
        self.effects=[p for p in self.effects if self.time-p[2]<.7]
        for shot in self.shots[:]:
            i,x,q=shot;shot[1]+=dt*2.2
            if shot[1]>=q.x:
                self.shots.remove(shot)
                if q not in self.enemies:continue
                self.effects.append((q.x,i,self.time))
                if i==2:q.frozen=3
                else:q.hp-=25
                if q.hp<=0:
                    self.enemies.remove(q)
                    if not self.practice:self.score+=100
        # Fired bolts survive both the caster's death and a later freeze.
        for bolt in self.bolts[:]:
            bolt.remaining-=dt
            if bolt.remaining<=1e-8 or (self.guard and (140+744*bolt.origin)*bolt.remaining/2<=68):
                self.bolts.remove(bolt)
                self.hit(bolt.damage,True)
                if self.end:return
        for q in self.enemies[:]:
            if q.frozen>0:
                q.frozen=max(0,round(q.frozen-dt,6))
                continue
            if self.practice and not self.training:continue
            q.x-=dt*(.023 if self.training else (.047,.078,.032)[q.kind])
            if q.x<=0:
                self.enemies.remove(q)
                self.hit((15,10,25)[q.kind])
                if self.end:return
                continue
            q.attack-=dt
            if q.attack<=1e-8:
                self.bolts.append(Bolt(q.x,(5,3,12)[q.kind]))
                q.attack=9 if self.training else (5,4,7)[q.kind]
        if self.practice:
            if not self.enemies:self.enemies.append(Enemy(0,.81))
            return
        self.wait-=dt
        wave=WAVES[self.wave-1]
        if self.spawn<len(wave) and self.wait<=0:
            self.enemies.append(Enemy(wave[self.spawn]));self.spawn+=1;self.wait=3.8
        if not self.enemies and not self.bolts and self.spawn==len(wave):
            if self.wave==3:self.end='守护成功'
            else:self.wave+=1;self.spawn=0;self.wait=2

class Lab:
    conditions=('正常','倾斜','遮挡')
    def __init__(self):
        self.target=1;self.cond=0;self.size=3;self.records={};self.due=None
    def rows(self,mode,k=None):
        return self.records.setdefault((mode,self.target,self.cond if k is None else k),[])
    def sample(self,mode,g,c):
        row=self.rows(mode)
        if len(row)<self.size:row.append((g,c))
        self.due=None
    def stats(self,mode,k,threshold):
        rows=self.rows(mode,k)
        ok=bad=0
        for g,c in rows:
            if g=='neutral' or c<threshold:continue
            if g==GESTURES[self.target]:ok+=1
            else:bad+=1
        return len(rows),ok,bad,len(rows)-ok-bad


TITLES=['魔法师的眼睛','看不见的骨架','AI 的语言','第一颗火球','解锁五种魔法','魔力危机','失控的魔法','AI 也会犯错','毕业挑战']
GOALS=['抬手再放下，找出输入变化。','切到关键点层，弯曲一根手指。','读取手势，握拳让法力上升。','张开手掌，让火球击中目标。','补全不同手势对应的魔法。','法力至少 20 时才释放火球。','用 ready 判断火球是否可用。','填写置信度门槛，再进入实验。','设计自己的规则，守住三波怪物。']
HINTS=['试试看左右手是否都能识别。','比较指尖和手腕的位置。','读取结果是字符串，用 == 比较。','调用技能需要在末尾加括号。','蓄力时冰冻，来弹时防御，受伤后治愈。','比较 19 和 20，边界应当包含 20。','按住手势只触发一次，换手再试。','对同一批样本比较不同门槛。','试试生命低时用张掌治愈水晶。']
HEAD='def update(magic):\n    g = magic.get_gesture()\n'
LINES=[f'    {"elif" if i else "if"} g == "{g}":\n        magic.{CALLS[i]}()\n' for i,g in enumerate(GESTURES)]
ALL=HEAD+''.join(LINES)
FIRE='    if g == "open_palm":\n        magic.cast_fireball()'
ANS=[ALL,ALL,HEAD+LINES[0],HEAD+FIRE,ALL,HEAD+'    if magic.mana >= 20:\n        if g == "open_palm":\n            magic.cast_fireball()',HEAD+'    if magic.ready("fireball"):\n        if g == "open_palm":\n            magic.cast_fireball()',HEAD+'    if magic.get_confidence() >= 0.7:\n        if g == "open_palm":\n            magic.cast_fireball()',ALL.replace('        magic.cast_fireball()','        if magic.hp < 40 and magic.mana >= 40:\n            magic.heal()\n        else:\n            magic.cast_fireball()')]
BLANKS=[[],[],['magic.get_gesture()'],['magic.cast_fireball()'],['magic.cast_ice()','magic.heal()','magic.shield()'],['magic.mana >= 20'],['magic.ready("fireball")'],['0.7'],[]]
def starter(n):
    if n==8:return ALL.rstrip()
    s=ANS[n]
    for word in BLANKS[n]:s=s.replace(word,'____',1)
    return s.rstrip()
def threshold(src):
    for n in ast.walk(ast.parse(src)):
        if isinstance(n,ast.Compare) and 'get_confidence' in ast.unparse(n.left) and isinstance(n.ops[0],ast.GtE) and isinstance(n.comparators[0],ast.Constant):
            v=n.comparators[0].value
            if type(v) in (float,int) and .01<=v<=1:return v
    raise ValueError('请用 magic.get_confidence() >= 0.7 这样的条件')
def check(n,src):
    fn=compile_rule(src)
    limit=threshold(src) if n==7 else .65
    if n<2:return fn,limit,'观察手势变化，然后进入下一步'
    count=0;seen=set()
    for i,g in enumerate(GESTURES):
        for mana,cd,c in [(100,0,1),(19,0,1),(20,1,1),(20,0,1),(80,0,limit-.01),(80,0,limit)]:
            e=Game();e.mana=mana;e.cd[1]=cd
            got=decide(fn,e,g,c)
            want=[None,None,0 if not i else None,1 if i==1 else None,i,
                  1 if i==1 and mana>=20 else None,1 if i==1 and not cd else None,
                  1 if i==1 and c>=limit else None,None][n]
            if n!=8 and want!=got:
                label='不施法' if want is None else NAMES[want]
                raise ValueError(f'{HANDS[i]} / 法力{mana} / 冷却{cd}秒 / 分数{c:.2f} 应{label}')
            count+=1;seen.add(got)
    if n==8 and not {0,1}<=seen:raise ValueError('挑战建议保留蓄能和火球，请检查手势映射')
    return fn,limit,f'{count} 组'+('运行检查通过' if n==8 else '测试通过')


def main(cmd='reset',n=8,src='',dt=.04,g='neutral',c=0,**kw):
    global game,fn,lim,idx
    msg=''
    if cmd!='tick':
        if cmd=='check':
            f,l,msg=check(n,src)
        else:
            f=compile_rule(src or ALL)
            l=threshold(src) if n==7 and src else .65
            for h in GESTURES:decide(f,Game(),h,1)
        if cmd=='reset' or n!=idx:game=Game(n!=8,3<=n<=6)
        idx=n;fn=f;lim=l;game.gate=Gate()
    else:
        if game.practice and n in (3,5,6,7) and game.mana<20 and game.hold<=0:game.mana=80
        game.tick(dt,g,c,fn,lim)
    e=game
    return dict(hp=e.hp,mana=e.mana,score=e.score,wave=e.wave,guard=e.guard,time=e.time,g=e.g,act=e.action,charging=e.charging,cd=e.cd,shots=[a[:2] for a in e.shots],effects=e.effects,enemies=[vars(q) for q in e.enemies],bolts=[vars(q) for q in e.bolts],msg=e.msg,end=e.end,feedback=e.feedback,limit=lim,grade=msg)


def call(raw):
    try:return json.dumps(main(**json.loads(raw)),ensure_ascii=False)
    except Exception as ex:
        line=getattr(ex,'lineno',None)
        msg=str(ex)
        if isinstance(ex,SyntaxError):msg='检查缩进、括号和冒号'
        if isinstance(ex,NameError):msg='请补全空格并检查拼写：'+str(ex.name)
        return json.dumps(dict(error=(f'第 {line} 行 · ' if line else '')+msg[:130]),ensure_ascii=False)
