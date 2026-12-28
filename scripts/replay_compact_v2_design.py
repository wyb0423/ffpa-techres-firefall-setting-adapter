"""Optional NumPy replay. Keep the third draft's input draws in their original order.

Only input generation comes from the experiment. The game scripts below are evaluated
by the same World runner as the regression tests, including the agenda and settlement.
"""
import argparse
from pathlib import Path

import numpy as np

from check_compact_v2_distribution import regular, rosters
from check_compact_v2_voting import delegation, F


SCENES = ['early','multi','industry','liberal','revision','cold','turn','sticky']
MUS = [[0,0,0,0],[0,0,0,0],[.25,.38,.12,.06],[.76,.68,.94,.88],
       [-.70,-.48,-.95,-.94],[0,0,0,0],[.9,.8,1.,.97],[0,0,0,0]]
GROUPS = ['free_trade mercantilism protectionism isolationism',
          'interventionism laissez_faire command_economy cooperative_ownership',
          'worker_protections regulatory_bodies no_workers_rights',
          'wage_subsidies old_age_pension poor_laws no_social_security',
          'no_migration_controls migration_controls closed_borders',
          'multicultural cultural_exclusion racial_segregation subjecthood national_supremacy ethnostate official_nationality',
          'professional_army mass_conscription national_militia peasant_levies',
          'no_health_system public_health_insurance private_health_insurance charitable_health_system ffpa_primary_care_clinics',
          'child_labor_allowed restricted_child_labor compulsory_primary_school',
          'anti_strike_laws corporatized_unions combination_acts right_to_associate factory_councils guild_system',
          'traditionalism agrarianism ffpa_emergency_rationing industry_banned extraction_economy', 'slavery_banned']
NAMES = [s for g in GROUPS for s in g.split()]
IDX = {k:i for i,k in enumerate(NAMES)}

def to_flags(laws):
    return np.array([[name in x for x in laws] for name in NAMES])

def world(seed,scene,rows):
    rng=np.random.default_rng(seed)
    pool = rows
    n=int(rng.integers(55,96))
    pick=rng.choice(len(pool),n,replace=False)
    original=to_flags([pool[i] for i in pick])
    # Rank-size curve, irregular gaps. Synthetic inputs to the current diplomatic weight formula.
    i=np.arange(n)
    scale=(2.5/(i+2.5))**1.39*rng.lognormal(0,.29,n)
    scale=np.sort(scale)[::-1]
    scale=scale/scale[0]*rng.uniform(.78,1.35)
    major=i<rng.integers(10,17)
    great=i<rng.integers(4,8)
    rank=np.where(great,42,np.where(major,18,np.where(i<n*.53,4,0)))
    k=2 if scene=='cold' else int(rng.integers(3,6))
    blocs=rng.integers(0,k,n)
    blocs[rng.random(n)<(.10 if scene=='cold' else .41)]=-1
    blocs[:k]=np.arange(k)
    same=(blocs[:,None]==blocs[None,:])&(blocs[:,None]>=0)
    np.fill_diagonal(same,False)
    lead=(i[:,None]>=k)&(blocs[:,None]==i[None,:])
    spread=.46 if scene not in ('liberal','revision') else .25
    centers=rng.normal(0,spread,(k,4))
    if scene=='cold': centers=np.array([[.9,.42,.64,.82],[-.9,-.42,-.64,-.82]])
    tilt=rng.normal(0,.24,4)
    mu=np.array(MUS[SCENES.index(scene)])
    base=rng.normal(0,.65,(n,4))+tilt+np.where((blocs!=-1)[:,None],centers[blocs],0)
    base+=rng.normal(0,.28,(n,1))
    shock=rng.normal(0,.21,(8,n,4))
    rel=rng.normal(0,32,(n,n))
    rel=(rel+rel.T)/2+same*43+lead*15+lead.T*15
    if scene=='cold': rel-=((blocs>=0)[:,None]&(blocs>=0)[None,:]&~same)*34
    np.fill_diagonal(rel,0)
    u=np.triu(rng.random((n,n)),1)
    u=u+u.T
    alliance=(rel>28)&(u<np.where(same,.16,.05))
    pact=(rel>20)&~alliance&(u<np.where(same,.30,.12))
    enemy=(rel<-45)&(u<.42)
    tech=rng.normal(0,1,n)+np.log1p(scale*12)
    affluence=rng.normal(0,2,n)+2.3*np.log1p(scale*10)
    # Draw all exogenous inputs independently of previous voting outcomes.
    for t in range(8):
        era={'early':.05,'industry':.85}.get(scene,.46)+.035*t
        politics=base+mu+shock[t]
        if scene=='turn' and t>=4: politics-=2*mu
        market,welfare,migration,secure=politics.T
        gdp=scale*2400*(.49+era)*rng.lognormal(0,.14,n)
        prestige=scale*6000*rng.lognormal(0,.18,n)
        army=scale*7000*rng.lognormal(-secure*.22,.19,n)
        navy=scale*3600*rng.lognormal(0,.30,n)
        weight=3+rank+1600*gdp/(gdp+8000)+1200*prestige/(prestige+24000)+300*army/(army+15000)+300*navy/(navy+12000)
        weight+=np.where(i<k,12+np.minimum(18,same.sum(axis=1)*2),0)
        council=np.argsort(-weight)[:5]
        weight[council]*=1.08
        weight[0]*=1.10
        w=np.rint(weight).astype(int)
        sol=9+era*7+affluence+rng.normal(0,.7,n)
        lit=np.clip(.39+.41*era+.13*tech,0,1)
        debt=np.clip(rng.gamma(1.8,.115,n),0,.95)
        exports=rng.lognormal(0,.78,n)*gdp*250*np.exp(.32*market)
        inf=np.clip(rng.exponential(10,n)+np.maximum(0,-secure)*13+major*3,0,100)
        attack=rng.random(n)<np.clip(.055-.058*secure,0,.4)
        gov=politics+rng.normal(0,.50,(n,4))
        ind=(gov[:,0]-gov[:,1]>.30)
        policy=rng.normal(0,.76,(n,6))
        a,b,c,d,e,h=policy.T
        f=original.copy()
        def reform(groups,options):
            mask=rng.random(n)<min(.99,era*1.16)
            if scene=='early' and t==0: mask[:]=False
            if scene=='turn' and t>=4: mask[:]=True
            for group in groups:
                for key in GROUPS[group].split(): f[IDX[key],mask]=False
            for key,cond in options.items(): f[IDX[key],mask]=cond[mask]
        x=market+a
        reform([0],{'free_trade':x>.45,'protectionism':(x<=.45)&(x>-.55),'mercantilism':(x<=-.55)&(x>-1.6),'isolationism':x<=-1.6})
        x=market+b
        reform([1,10],{'laissez_faire':x>.88,'interventionism':(x<=.88)&(x>-.67),
                       'cooperative_ownership':(x<=-.67)&(x>-1.18),'command_economy':x<=-1.18})
        x=welfare+c+.55*(era-.5)
        reform([2],{'worker_protections':x>.65,'regulatory_bodies':(x<=.65)&(x>-.75),'no_workers_rights':x<=-.75})
        x=welfare+d+.75*(era-.5)
        reform([3],{'old_age_pension':x>1.25,'wage_subsidies':(x<=1.25)&(x>.75),
                    'poor_laws':(x<=.75)&(x>-.63),'no_social_security':x<=-.63})
        x=migration+e
        reform([4],{'no_migration_controls':x>.65,'migration_controls':(x<=.65)&(x>-1.4),'closed_borders':x<=-1.4})
        x=migration+h
        reform([5],{'multicultural':x>.95,'cultural_exclusion':(x<=.95)&(x>-.6),
                    'racial_segregation':(x<=-.6)&(x>-1.1),'national_supremacy':(x<=-1.1)&(x>-1.65),'ethnostate':x<=-1.65})
        x=secure+rng.normal(0,.86,n)
        reform([6],{'professional_army':(x<.55)&(x>=-1.2),'mass_conscription':x<-1.2,'national_militia':x>=.55})
        reform([7],{'public_health_insurance':welfare>-.35,'charitable_health_system':welfare<=-.35})
        reform([8],{'compulsory_primary_school':welfare>0,'restricted_child_labor':welfare<=0})
        reform([9],{'right_to_associate':welfare>-.3,'corporatized_unions':welfare<=-.3})
        strategy=np.tanh(politics+rng.normal(0,.52,(n,4)))
        ideology=np.clip(29-17*np.linalg.norm(politics[:,None]-politics[None,:],axis=2),-60,60)
        # Materialise an independent record for each session.
        keys='n i t scene w council major great same lead alliance pact enemy rel gov ind inf attack sol lit debt exports gdp prestige army navy tech f strategy ideology'
        facts=locals()
        sample={key:facts[key] for key in keys.split()}
        sample['rngseed']=seed*19+t
        yield sample


def sessions(rows, scene, seed):
    w = None
    for x in world(seed, scene, rows):
        if w is None:
            w = delegation(int(x["n"]))
        for i, c in enumerate(w.countries):
            m, l, a, s = x["gov"][i]
            # Discretize correlated synthetic interests into a three-group cabinet.
            interests = dict(industrialists=m-l+.3*a, intelligentsia=a+.6*l+.3*m,
                             armed_forces=-s, trade_unions=l-.25*m, rural_folk=l*.5-m*.6,
                             petty_bourgeoisie=-a-.2*s, landowners=-m-l, devout=-.7*a-.3*l)
            cabinet = set(sorted(interests, key=interests.get, reverse=True)[:3])
            m, l, a, s = x["strategy"][i]
            strategies = set()
            if abs(s) > .35:
                strategies.add("rules_based_security" if s > 0 else "security_state_revisionism")
            if abs(a) > abs(l) and abs(a) > .4:
                strategies.add("progressive_agenda" if a > 0 else "nationalist_agenda")
            elif abs(l) > .4:
                strategies.add("egalitarian_agenda" if l > 0 else "conservative_agenda")
            if m > .42:
                strategies.add("industrial_expansion")
            elif l > .45:
                strategies.add("placate_population")
            f = w.facts[c]
            f.update(laws={"law_type:law_"+k for k, present in zip(NAMES, x["f"][:, i]) if present},
                     infamy=float(x["inf"][i]), gdp=1e6*float(x["gdp"][i]), scaled_debt=float(x["debt"][i]),
                     government=cabinet, strategies={"ai_strategy_"+k for k in strategies},
                     average_sol=float(x["sol"][i]), total_export_value=float(x["exports"][i]),
                     ffpa_sc_v2_major=bool(x["major"][i]), is_at_war=bool(x["attack"][i]),
                     relations=dict(zip(w.countries, x["rel"][i])), any_scope_treaty=[],
                     rivalry={p for j,p in enumerate(w.countries) if x["enemy"][i,j]})
            if x["attack"][i]:
                w.facts["war"+c].update(prev=c, initiator=c, is_war=True)
                f["any_diplomatic_play"] = ["war"+c]
            w.vars[c][F+"diplo_weight"] = int(x["w"][i])
            w.vars[c].pop(F+"council_member", None)
            if i in x["council"]:
                w.vars[c][F+"council_member"] = 1
            for j, p in enumerate(w.countries):
                if x["lead"][i,j]:
                    f["power_bloc.power_bloc_leader"] = p
                if x["alliance"][i,j] or x["pact"][i,j]:
                    kind = "alliance" if x["alliance"][i,j] else "defensive_pact"
                    tr = c + "-" + p
                    w.facts[tr].update(first_country=c, second_country=p, parties={c,p}, any_scope_article=[kind])
                    w.facts[kind]["has_type"] = kind
                    f["any_scope_treaty"].append(tr)
        yield w


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--firefall-root", type=Path, required=True)
    parser.add_argument("--core-root", type=Path)
    parser.add_argument("--seed", type=int, default=20291228)
    parser.add_argument("--worlds", type=int, default=50)
    args = parser.parse_args()
    for label, profiles in rosters(args.firefall_root, args.core_root):
        print(label, args.seed, flush=True)
        laws = [{key.removeprefix("law_type:law_") for key in row} for row in profiles]
        regular(laws, "multi", args.seed + 1000, args.worlds, sessions)
