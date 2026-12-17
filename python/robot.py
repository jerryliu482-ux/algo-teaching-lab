import json,ast
from dataclasses import dataclass, replace
from collections import deque
from random import Random
from typing import NamedTuple

DIRECTIONS=((-1,0),(0,1),(1,0),(0,-1))
KINDS=('health','energy','power','shield','crystal')
LABELS=('医疗包','电池','强化芯片','护盾','水晶')
DNAME='上右下左'
def step(p,d):
    a,b=DIRECTIONS[d]
    return p[0]+a,p[1]+b
def dist(p,q):return abs(p[0]-q[0])+abs(p[1]-q[1])
def inside(p):return all(0<=a<15 for a in p)
def field():
    blocks={(1,3),(2,3),(3,3),(3,4),(5,1),(5,2),(6,5),(5,5),(1,6),(3,7),(7,3)}
    return [[int((min(i,14-i),min(j,14-j)) in blocks) for j in range(15)] for i in range(15)]

@dataclass(frozen=True)
class Unit:
    position:tuple
    hp:int=100
    energy:int=100
    attack:int=20
    shield:int=0
    score:int=0
    direction:int=1

class Item(NamedTuple):
    position:tuple
    kind:str
class Bullet(NamedTuple):
    position:tuple
    direction:int
    damage:int
    owner:int
    left:int=5
class Action(NamedTuple):
    kind:str
    direction:int=0
    reason:str=''
    target:tuple=None

@dataclass(frozen=True)
class View:
    me:Unit
    walls:tuple
    items:tuple
    enemies:tuple
    shots:tuple
    turn:int
    side:int
    conflict:bool=False
    history:tuple=()
    def change_direction(self):
        for d in range(4):
            if self.can_move(d) and step(self.position,d) not in self.history[-2:]:
                return Action('MOVE',d,'换一条路')
        return self.wait('没有新的出口')
    @property
    def position(self):return self.me.position
    @property
    def hp(self):return self.me.hp
    @property
    def shield(self):return self.me.shield
    @property
    def energy(self):return self.me.energy
    @property
    def attack(self):return self.me.attack
    def distance(self,p):return dist(self.position,p)
    def scan_items(self,kind=None):return [x for x in self.items if not kind or x.kind==kind]
    def scan_enemies(self):return list(self.enemies)
    def scan_bullets(self):return list(self.shots)
    def free(self,p):return inside(p) and not self.walls[p[0]][p[1]]
    def can_move(self,d):
        if d not in range(4):return False
        p=step(self.position,d)
        return self.free(p) and all(e.position!=p for e in self.enemies)
    def aim(self):
        for d in range(4):
            p=self.position
            for _ in range(5):
                p=step(p,d)
                if not self.free(p):break
                if any(e.position==p for e in self.enemies):return d
    def enemy_in_range(self):return self.aim()!=None
    def bullet_is_coming(self):
        return any(step(b.position,b.direction)==self.position for b in self.shots)
    def move(self,d):return Action('MOVE',d,'按方向移动')
    def shoot(self,d):return Action('SHOOT',d,'定向发射')
    def wait(self,reason='恢复能量'):return Action('WAIT',0,reason)
    def attack_enemy(self):
        d=self.aim()
        return self.wait('无直线目标') if d is None else Action('SHOOT',d,'对手在射程内',self.enemies[0].position)
    def dodge(self):
        danger={step(b.position,b.direction) for b in self.shots}
        for d in range(4):
            if self.can_move(d) and step(self.position,d) not in danger:
                return Action('MOVE',d,'避开下一格弹道',step(self.position,d))
        return self.wait('无安全方向')
    def route(self,targets,reason):
        todo=deque([(self.position,None)])
        seen={self.position}
        while todo:
            p,first=todo.popleft()
            if p in targets and first is not None:return Action('MOVE',first,reason,p)
            for i in range(4):
                d=(i+2*self.side)%4
                q=step(p,d)
                if q not in seen and self.free(q) and (first!=None or self.can_move(d)):
                    seen.add(q)
                    todo.append((q,d if first is None else first))
        return self.wait('无可达目标')
    def move_towards(self,p):return self.route([p],'前往目标')
    def find(self,k):return self.route([x.position for x in self.scan_items(k)],'寻找'+LABELS[KINDS.index(k)])
    def find_health(self):return self.find('health')
    def find_energy(self):return self.find('energy')
    def collect_power(self):return self.find('power')
    def explore(self):
        if self.conflict:
            if (self.turn//2+self.side)%2:return self.wait("错峰让路")
            for j in range(4):
                d=(j+self.turn)%4
                if self.can_move(d):return Action("MOVE",d,"绕开冲突")
        
        if self.enemies:
            p=self.enemies[0].position
            a=self.route([step(p,d) for d in range(4)],'接近对手')
            if a.kind=='MOVE':return a
        a=self.route([x.position for x in self.items if x.kind not in ('energy','health') or
                      (x.kind=='health' and self.hp<100) or (x.kind=='energy' and self.energy<90)],'探索补给')
        if a.kind=='MOVE':return a
        path=[(7,7),(2,7),(7,12),(12,7),(7,2)]
        return self.route([path[(self.turn//10+self.side*2)%5]],'巡查地图')

def observe(g,i):
    me=g.units[i]
    see=lambda p:dist(me.position,p)<=4
    other=g.units[1-i]
    return View(me,tuple(map(tuple,g.grid)),tuple(Item(p,k) for p,k in g.items.items() if see(p)),
        (other,) if see(other.position) else (),tuple(b for b in g.shots if see(b.position)),g.turn,i,bool(g.actions and g.actions[i].reason=="移动冲突"),tuple(g.history[i][-8:]))

class Game:
    def __init__(self,seed=42,demo=False):
        self.seed=seed
        self.rng=Random(seed)
        self.grid=field()
        self.turn=0
        self.units=[Unit((7,1)),Unit((7,13),direction=3)]
        self.shots=[]
        self.items={}
        self.events=[]
        self.actions=[]
        self.outcome=None
        self.picks=[0,0]
        self.hits=[0,0]
        self.results=['等待开局']*2
        for k in KINDS+('crystal','power','energy'):self.spawn(k,True)
        if demo:
            self.units=[Unit((7,5),hp=30),Unit((7,9),direction=3)]
            self.items={(7,4):'health',(7,10):'crystal'}
        self.history=[[u.position] for u in self.units]
    def free(self,p):
        return inside(p) and not self.grid[p[0]][p[1]]
    def spawn(self,k,pair=False):
        if len(self.items)>=18:return
        used=set(self.items)|{x.position for x in self.units+self.shots}
        legal=[(r,c) for r in range(15) for c in range(15) if self.free((r,c)) and (r,c) not in used]
        choices=[(r,c) for r,c in legal if not pair or (c<7 and (r,14-c) in legal)]
        if not choices:return
        r,c=self.rng.choice(choices)
        self.items[r,c]=k
        if pair:self.items[r,14-c]=k
    def log(self,i,msg):self.events.append((self.turn+1,i,msg))
    def decide(self,v,f):
        try:
            a=f(v)
            if not isinstance(a,Action) or a.kind not in ('WAIT','MOVE','SHOOT') or type(a.direction)!=int or not 0<=a.direction<4 or not isinstance(a.reason,str):
                return v.wait('非法行动')
            if v.energy<{'WAIT':0,'MOVE':1,'SHOOT':5}[a.kind]:return v.wait('能量不足')
            if a.kind=='MOVE' and not self.free(step(v.position,a.direction)):return v.wait('墙壁或边界')
            return a
        except Exception as e:return v.wait('策略异常 '+type(e).__name__)
    def tick(self,functions):
        if self.outcome is not None:return
        views=[observe(self,i) for i in range(2)]
        aa=[self.decide(views[i],functions[i]) for i in range(2)]
        old=[v.position for v in views]
        dest=[step(p,a.direction) if a.kind=='MOVE' else p for p,a in zip(old,aa)]
        if dest[0]==dest[1] or dest==old[::-1]:
            aa=[v.wait('移动冲突') if a.kind=='MOVE' else a for v,a in zip(views,aa)]
            dest=old
        self.actions=aa
        self.results=[]
        for i,a in enumerate(aa):
            u=self.units[i]
            cost={'MOVE':1,'SHOOT':5,'WAIT':-2}[a.kind]
            u=replace(u,position=dest[i],energy=min(100,u.energy-cost),direction=a.direction if a.kind!='WAIT' else u.direction)
            msg={'WAIT':'等待','MOVE':'移动 '+DNAME[a.direction],'SHOOT':'发射 '+DNAME[a.direction]}[a.kind]
            k=self.items.pop(dest[i],None)
            if k:
                attr,delta,cap=dict(zip(KINDS,[('hp',30,100),('energy',40,100),('attack',5,35),('shield',20,40),('score',10,9999)]))[k]
                u=replace(u,**{attr:min(cap,getattr(u,attr)+delta)})
                msg+=' +'+LABELS[KINDS.index(k)]
                self.picks[i]+=1
            self.results.append(msg)
            self.units[i]=u
            self.history[i].append(u.position)
            self.log(i,msg+' · '+a.reason)
        live=[]
        damage=[0,0]
        for b in self.shots:
            q=step(b.position,b.direction)
            if not self.free(q):continue
            i=1-b.owner
            if q==dest[i]:
                damage[i]+=b.damage
                self.hits[b.owner]+=1
            elif b.left>1:live.append(b._replace(position=q,left=b.left-1))
        for i,a in enumerate(aa):
            u=self.units[i]
            if damage[i]:
                self.units[i]=replace(u,hp=max(0,u.hp-max(0,damage[i]-u.shield)),shield=max(0,u.shield-damage[i]))
                self.log(i,'命中承伤 '+str(damage[i]))
            if a.kind=='SHOOT':live.append(Bullet(u.position,a.direction,u.attack,i))
        self.shots=live
        if (self.turn+1)%6==0:self.spawn(self.rng.choice(KINDS))
        self.turn+=1
        a,b=self.units
        if min(a.hp,b.hp)==0:self.outcome=2 if a.hp==b.hp else int(b.hp>a.hp)
        elif self.turn>=200:
            rank=lambda u:(u.score,u.hp+u.shield,u.energy)
            self.outcome=2 if rank(a)==rank(b) else int(rank(b)>rank(a))



"""Single lesson. Code is split at | into editable and teacher-owned parts."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Task:
    title:str
    question:str
    goal:str
    hint:str
    start:str
    answer:str
    mistake:str
    entry:str
    skills:tuple

TASKS=[
 Task('唤醒机器人','为什么蓝方一直站在原地？','调用探索函数，迈出第一步。','点左侧「探索」，把 ____ 替换成一次函数调用。',
 """def wake(bot):
    return ____""",
 """def wake(bot):
    return bot.explore()""",
 """def wake(bot):
    bot.explore()""",
 """def decide(bot):
    return wake(bot)""",('探索',)),
 Task('急救中心','生命不足时，怎样让机器人自己找药？','生命低于 40 且有医疗包时去补给，否则等待。','先判断生命，再确认有药。无目标时要返回等待行动。',
 """def heal(bot):
    if bot.hp < 40 and bot.scan_items("health"):
        return ____
    return ____""",
 """def heal(bot):
    if bot.hp < 40 and bot.scan_items("health"):
        return bot.find_health()
    return bot.wait()""",
 """def heal(bot):
    return bot.find_health()""",
 """def decide(bot):
    return heal(bot)""",('医疗包','等待','扫描补给','生命')),
 Task('不同的性格','同样是 50 点生命，为什么选择不同？','定义 need_heal。只有生命严格低于参数才返回 True。','用 limit 代替写死的数字。想想 hp 刚好等于 limit 时会怎样。',
 """def need_heal(bot, limit):
    return ____""",
 """def need_heal(bot, limit):
    return bot.hp < limit""",
 """def need_heal(bot, limit):
    return bot.hp <= limit""",
 """def decide(bot):
    if need_heal(bot, 70):
        return bot.find_health()
    return bot.wait()""",('生命','医疗包','等待')),
 Task('装备超市','换一种补给就要重写一个函数吗？','让 collect 按 item 参数选择目标，没找到就等。','用 bot.find(item) 复用同一个函数，item 是变量，不加引号。',
 """def collect(bot, item):
    return ____""",
 """def collect(bot, item):
    return bot.find(item)""",
 """def collect(bot, item):
    return bot.find("health")""",
 """def decide(bot):
    return collect(bot, "shield")""",('按名称寻找','扫描补给','护盾','强化','水晶','电池')),
 Task('危险等级','函数怎样把判断结果交给别人？','来弹返回 3，生命低于 30 返回 2，可攻击返回 1，否则 0。','按危险等级从高到低判断。每次 return 都结束当前函数。',
 """def danger_level(bot):
    if ____:
        return 3
    if bot.hp < 30:
        return ____
    if ____:
        return 1
    return ____""",
 """def danger_level(bot):
    if bot.bullet_is_coming():
        return 3
    if bot.hp < 30:
        return 2
    if bot.enemy_in_range():
        return 1
    return 0""",
 """def danger_level(bot):
    if bot.hp < 30:
        return 2
    return 0""",
 """def decide(bot):
    level = danger_level(bot)
    if level == 3: return bot.dodge()
    if level == 2: return bot.find_health()
    if level == 1: return bot.attack_enemy()
    return bot.explore()""",('来弹','生命','射程','躲避')),
 Task('战术指挥中心','三个小函数怎样一起工作？','防守负责躲避，进攻负责射击，搜集负责找水晶。','从下方主函数看调用顺序。每个辅助函数应返回一个行动。',
 """def defend(bot):
    ____

def attack(bot):
    ____

def gather(bot):
    ____""",
 """def defend(bot):
    return bot.dodge()

def attack(bot):
    return bot.attack_enemy()

def gather(bot):
    return bot.find("crystal")""",
 """def defend(bot):
    return bot.wait()
def attack(bot):
    return bot.attack_enemy()
def gather(bot):
    return bot.find("crystal")""",
 """def decide(bot):
    if bot.bullet_is_coming(): return defend(bot)
    if bot.enemy_in_range(): return attack(bot)
    return gather(bot)""",('躲避','攻击','水晶')),
 Task('失去记忆','为什么机器人在两个格子之间反复横跳？','只在最近四步为 ABAB 且 A、B 不同时返回 True。','不足四项时不比较。比较倒数第 1 与 3 项、第 2 与 4 项，排除原地等待。',
 """def is_stuck(history):
    if len(history) < 4:
        return False
    a, b, c, d = history[-4:]
    return ____""",
 """def is_stuck(history):
    if len(history) < 4:
        return False
    a, b, c, d = history[-4:]
    return a == c and b == d and a != b""",
 """def is_stuck(history):
    return False""",
 """def decide(bot):
    if is_stuck(bot.history):
        return bot.change_direction()
    return bot.move(3 if bot.position[1] == 6 else 1)""",('历史','换方向','移动')),
 Task('陷入沉思','为什么调用了等待，能量还是不变？','修复死循环。能量未满时等待一回合，满了就探索。','把 while 改成 if，并用 return 把等待行动交给引擎。',
 """def charge(bot):
    while bot.energy < 100:
        bot.wait()
    return bot.explore()""",
 """def charge(bot):
    if bot.energy < 100:
        return bot.wait()
    return bot.explore()""",
 """def charge(bot):
    while bot.energy < 100:
        bot.wait()
    return bot.explore()""",
 """def decide(bot):
    return charge(bot)""",('等待','探索','能量')),
 Task('机器人冠军赛','你能组合自己的技能，赢得一场比赛吗？','主函数已开放。让三个场景都有合法行动，再完成对战。','先做一个可靠的保底行动。试着加入能量、回血、躲避和进攻判断。',
 """def decide(bot):
    ____""",
 """def need_heal(bot, limit):
    return bot.hp < limit
def survive(bot):
    if bot.bullet_is_coming():
        return bot.dodge()
    if need_heal(bot, 40):
        if bot.scan_items("health"):
            return bot.find_health()

def decide(bot):
    action = survive(bot)
    if action:
        return action
    if bot.enemy_in_range():
        return bot.attack_enemy()
    return bot.explore()""",
 """def decide(bot):
    if bot.enemy_in_range():
        return bot.attack_enemy()""",'',('攻击','探索','来弹','躲避','医疗包'))
]

A=(7,5)
B=(7,6)
C=(7,7)
def scene(i,k=0):
    g=Game(42)
    if i==8 and k==0:return g
    g.items={}
    hp,energy,enemy=75,100,(7,12)
    if i==0:g.items[(7,6) if k==0 else (7,4)]='crystal'
    if i in (1,2):
        hp=([30,40,80,20] if i==1 else [50,50,40,20,80])[k]
        if i!=1 or k!=3:g.items[7,4]='health'
    if i==3:
        g.units[0]=Unit((7,7))
        g.items={(7,6):'shield',(7,8):'crystal',(8,7):'energy',(6,7):'power'}
    if i in (4,5,8):
        if k==0 or (i==8 and k==1):
            g.shots=[Bullet((7,6),3,20,1)]
            hp=20
        if k in (0,1,2):enemy=(7,9)
        if i==4 and k==1:hp=20
        if i==4 or i==8:g.items[7,4]='health'
        if i==5:
            g.items[7,4]='crystal'
            if k==2:enemy=(7,12)
    if i==7:energy=[60,100,98][k]
    if i==6:
        h=[[A,B,A,B],[A,A,A,A],[A,B],[A,B,A,B,C],[B,A,B,A]][k]
        g.units[0]=Unit(h[-1])
    elif i!=3:g.units[0]=Unit(A,hp=hp,energy=energy)
    g.units[1]=Unit(enemy,direction=3)
    g.history=[[u.position] for u in g.units]
    if i==6:g.history[0]=h
    return g

CASES=[
 ['水晶在右','水晶在左'],
 ['生命30，有药','生命40，有药','生命80，有药','生命20，无药'],
 ['50 < 70','50 < 20','40 < 40','20 < 40','80 < 90'],
 ['护盾','水晶','电池','芯片','没有医疗包'],
 ['来弹且残血','残血可攻击','可以攻击','安全'],
 ['来弹','同排对手','附近水晶'],
 ['ABAB','AAAA','仅两项','ABABC','BABA'],
 ['能量60','能量100','能量98'],
 ['起始','来弹','对手在射程内']]
def locked(i,k=0):
    s=TASKS[i].entry
    if i==2:s=s.replace('70',str([70,20,40,40,90][k]))
    if i==3:s=s.replace('shield',['shield','crystal','energy','power','health'][k])
    return s
def label(a):
    return {'MOVE':'移动','SHOOT':'射击','WAIT':'等待'}[a.kind]+('上右下左'[a.direction] if a.kind!='WAIT' else '')

# 红方练习：在进攻前加入躲避判断
def decide(bot):
    if bot.enemy_in_range():
        return bot.attack_enemy()
    if bot.energy < 25 and bot.scan_items("energy"):
        return bot.find_energy()
    return bot.explore()

red=decide

def make(i,code,k=0):
    tree=ast.parse(code)
    for n in ast.walk(tree):
        if isinstance(n,(ast.For,ast.While,ast.Import,ast.ImportFrom,ast.ClassDef,ast.Lambda,ast.Try,ast.With)) or isinstance(n,ast.Attribute) and n.attr.startswith('_'):
            raise ValueError('每回合自动调用一次。请用 if 和 return，避免循环卡住。')
        if isinstance(n,ast.Name) and n.id=='____':raise ValueError('还有空格未填写')
    scope={'__builtins__':{'len':len,'min':min,'max':max,'abs':abs,'range':range,'sum':sum,'bool':bool}}
    exec(compile(tree,'学生代码','exec'),scope)
    if i!=8:exec(locked(i,k),scope)
    if 'decide' not in scope:raise ValueError('请保留 decide 函数')
    return scope

def grade(i,src):
    out=[]
    for k,name in enumerate(CASES[i]):
        v=observe(scene(i,k),0)
        def run(src):
            d=make(i,src,k)
            a=d['decide'](v)
            if not isinstance(a,Action):raise ValueError('机器人没有收到动作，请检查 return')
            info=label(a)
            if i==2:info=str(d['need_heal'](v,[70,20,40,40,90][k]))
            if i==4:info=str(d['danger_level'](v))
            if i==6:info=str(d['is_stuck'](v.history))
            return a,info
        a,show=run(src);b,want=run(TASKS[i].answer)
        ok=show==want and a[:2]==b[:2]
        if i==8:
            ok=(a.kind!='MOVE' or v.can_move(a.direction)) and (a.kind!='SHOOT' or v.energy>=5)
            want='合法行动'
        out.append([name,show,want,ok])
    return out
def main(cmd='reset',n=8,src='',mode=0,**kw):
    global game,blue,idx,op
    grades=None
    if cmd in ['reset','apply','check']:
        fn=make(n,src or TASKS[n].answer)['decide']
        if cmd=='check':grades=grade(n,src)
        candidate=scene(n)
        if not isinstance(fn(observe(candidate,0)),Action):raise ValueError('请用 return 返回一个动作')
        idx=n;blue=fn;game=candidate;op=mode
    if cmd=='tick':
        def checked(v):
            a=blue(v)
            if not isinstance(a,Action):raise ValueError('没有返回动作，请检查 return')
            return a
        def enemy(v):
            if idx!=8:return v.wait()
            if op==1 and v.hp<65 and v.scan_items('health'):return v.find_health()
            if op==2 and v.scan_items('crystal'):return v.find('crystal')
            return red(v)
        game.tick([checked,enemy])
        if game.actions[0].reason.startswith('策略异常'):raise ValueError(game.actions[0].reason)
    return dict(grid=game.grid,units=[vars(x) for x in game.units],items=list(game.items.items()),shots=game.shots,turn=game.turn,results=game.results,outcome=game.outcome,history=game.history[0][-4:],grades=grades)


def call(raw):
    try:return json.dumps(main(**json.loads(raw)),ensure_ascii=False)
    except Exception as ex:
        line=getattr(ex,'lineno',None)
        msg=str(ex)
        if isinstance(ex,SyntaxError):msg='检查缩进、括号和冒号'
        if isinstance(ex,NameError):msg='请补全空格并检查拼写：'+str(ex.name)
        return json.dumps(dict(error=(f'第 {line} 行 · ' if line else '')+msg[:130]),ensure_ascii=False)
