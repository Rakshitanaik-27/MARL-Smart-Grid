import pandas as pd
import streamlit as st

from views.state import get_sim, header

header("🧩 System Architecture", get_sim())

G = 'bgcolor="transparent" fontname="Helvetica" fontcolor="#dbe7f5"'
N = 'node [shape=box style="rounded,filled" fillcolor="#102441" color="#2f5585" fontcolor="#dbe7f5" fontname="Helvetica" fontsize=11]'
E = 'edge [color="#22d3ee" fontcolor="#7f97b5" fontname="Helvetica" fontsize=9]'

t1, t2, t3, t4, t5 = st.tabs(["Architecture", "Per-step data flow", "MARL workflow", "P2P workflow", "Blockchain workflow"])
with t1:
    st.graphviz_chart(f"""digraph {{ {G}; rankdir=LR; {N}; {E};
      subgraph cluster_ui {{ label="Presentation (Streamlit · views/)"; color="#1c3a63"; fontcolor="#22d3ee";
        ui1[label="Control Centre\\nDigital Twin"]; ui2[label="Households · Marketplace\\nBlockchain · Agents"]; ui3[label="Simulation Control\\nAnalytics · Architecture"]; }}
      subgraph cluster_core {{ label="Simulation core (core/)"; color="#1c3a63"; fontcolor="#22d3ee";
        sim[label="SmartGridSimulation\\n(simulation.py)" fillcolor="#0e7490"];
        prof[label="Solar & demand\\nprofiles.py"]; hh[label="Household + Battery\\nhousehold.py battery.py"];
        em[label="Energy management\\nenergy_management.py"]; mk[label="P2P market\\np2p_market.py"];
        st_[label="Settlement & wallets\\nsettlement.py"]; bc[label="Blockchain ledger\\nblockchain.py"]; }}
      subgraph cluster_ai {{ label="Agents (agents/)"; color="#1c3a63"; fontcolor="#22d3ee";
        mappo[label="MAPPO\\nshared actor + central critic"]; iql[label="IQL\\nper-house Q-tables"]; base[label="Baselines\\nrule / ToU / no-battery"]; }}
      subgraph cluster_off {{ label="Offline (never auto-run)"; color="#1c3a63"; fontcolor="#22d3ee";
        tr[label="training/\\ntrain_mappo · train_iql"]; ev[label="evaluation/\\nevaluate.py"]; mdl[label="models/*.npz" shape=cylinder]; res[label="results/*.json/csv" shape=cylinder]; }}
      prof->sim; sim->hh; sim->em; em->mk; mk->st_; st_->bc; mappo->sim[label="actions"]; iql->sim; base->sim;
      sim->ui1[label="state"]; sim->ui2; ui3->sim[label="config / controls"];
      tr->mdl; mdl->mappo; mdl->iql; ev->res; res->ui3; tr->sim[style=dashed label="same env"];
    }}""", width="stretch")
with t2:
    st.graphviz_chart(f"""digraph {{ {G}; rankdir=TB; {N}; {E};
      a[label="1. Observe\\nlocal demand, solar, SOC, prices"]; b[label="2. Agents choose actions\\n(MAPPO / IQL / baseline)"];
      c[label="3. Pre-market dispatch\\nself-consume, battery charge/discharge"]; d[label="4. Offers & requests\\n(capped by wallet balance)"];
      e[label="5. Market matching\\npro-rata / greedy / round-robin"]; f[label="6. Settlement\\nbuyer pays, seller paid, fee"];
      g[label="7. Validate + record block\\nSHA-256, Merkle, prev-hash"]; h[label="8. Post-market dispatch\\nunmatched → grid import / export"];
      i[label="9. Grid billing & rewards"]; j[label="10. Energy & money conservation checks\\n→ StepRecord → dashboard"];
      a->b->c->d->e->f->g->h->i->j; }}""", width="stretch")
with t3:
    st.graphviz_chart(f"""digraph {{ {G}; rankdir=LR; {N}; {E};
      env[label="Smart-grid environment\\n(randomised days)" fillcolor="#0e7490"];
      subgraph cluster_exec {{ label="Decentralised execution"; color="#1c3a63"; fontcolor="#22d3ee";
        o1[label="o₁ (H1 local obs)"]; o2[label="o₂ … oₙ"]; act[label="shared actor π(a|oᵢ)"]; }}
      subgraph cluster_train {{ label="Centralised training"; color="#1c3a63"; fontcolor="#22d3ee";
        cr[label="critic V(s_global)"]; gae[label="GAE advantages"]; ppo[label="PPO clipped update"]; }}
      env->o1; env->o2; o1->act; o2->act; act->env[label="aᵢ"]; env->cr[label="global state, rewards"];
      cr->gae->ppo->act[label="Δθ"]; }}""", width="stretch")
    st.markdown("**IQL**: each house keeps its own Q-table `Q_i(s,a)` and updates "
                "`Q ← Q + α (r + γ max Q(s′,·) − Q)` from its own reward only — fully independent learners.")
with t4:
    st.graphviz_chart(f"""digraph {{ {G}; rankdir=LR; {N}; {E};
      s[label="Surplus houses\\n(sellers)" fillcolor="#14532d"]; b[label="Deficit houses\\n(buyers)" fillcolor="#7f1d1d"];
      ob[label="Order book\\noffers / requests"]; m[label="Matching engine\\nno double allocation"];
      t[label="Trades\\nseller→buyer kWh"]; g[label="Main grid\\nfallback / export"]; bat[label="Battery\\n(stored before market)"];
      s->bat[label="action"]; s->ob[label="offer kWh"]; b->ob[label="request kWh"]; ob->m->t; m->g[label="unmatched"]; }}""", width="stretch")
with t5:
    st.graphviz_chart(f"""digraph {{ {G}; rankdir=LR; {N}; {E};
      a[label="Trade settled"]; b[label="Transaction JSON\\n+ tx_hash (SHA-256)"]; c[label="HMAC tags\\nbuyer & seller"];
      d[label="Validation\\nqty, price, funds, unique ID"]; e[label="Block\\nMerkle root + prev hash"]; f[label="Block hash\\nSHA-256(header)"];
      g[label="verify_chain()"]; h[label="CONFIRMED" fillcolor="#14532d"];
      a->b->c->d->e->f->g->h; }}""", width="stretch")

st.markdown("#### Module map")
st.dataframe(pd.DataFrame([
    ("config/settings.py", "All parameters, ToU tariff, validation"),
    ("core/profiles.py", "Synthetic solar & demand profiles, 6 household archetypes"),
    ("core/battery.py", "Battery capacity / power / efficiency limits"),
    ("core/household.py", "Household model and per-step energy record (StepFlows)"),
    ("core/energy_management.py", "Per-house dispatch before and after the market"),
    ("core/p2p_market.py", "Order book & three matching algorithms"),
    ("core/settlement.py", "Wallets, receipts, grid billing, money conservation"),
    ("core/blockchain.py", "SHA-256 hash chain, Merkle root, HMAC, verification, tamper demo"),
    ("core/simulation.py", "Step pipeline tying everything together"),
    ("agents/", "MAPPO, IQL, baselines, policy registry with honest fallback"),
    ("training/", "MARL training scripts (same environment as the dashboard)"),
    ("evaluation/evaluate.py", "Experiment runner producing results/"),
    ("visualization/", "Digital twin SVG, Plotly charts, theme"),
    ("views/", "Streamlit pages"), ("tests/", "pytest suite for physics, market, money, ledger, agents"),
], columns=["Module", "Responsibility"]), hide_index=True, width="stretch")
