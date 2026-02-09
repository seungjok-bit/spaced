"""
우주 데이터센터 예비설계 시뮬레이터 v3.0
Starlink-class 경량 설계 기준
"""

import streamlit as st
import numpy as np
import plotly.graph_objects as go
import json
from datetime import datetime
import math

# Constants
EARTH_RADIUS_KM = 6371
EARTH_MU = 398600.4418  # km³/s²
SOLAR_CONSTANT = 1361  # W/m²
STEFAN_BOLTZMANN = 5.67e-8  # W/(m²·K⁴)
SPEED_OF_LIGHT = 299792.458  # km/s
J2 = 1.08263e-3
OBLIQUITY = 23.4

# 컴퓨팅 모듈 사양
CPU_POWER_W = 300      # 1 CPU = 300W
GPU_POWER_W = 500      # 1 GPU = 500W
BOARD_CONFIG = "1 CPU + 2 GPU"  # 1 기판 구성
SINGLE_BOARD_POWER_W = CPU_POWER_W + 2 * GPU_POWER_W  # 1,300W
DUAL_BOARD_POWER_W = 1600  # Dual 기판 = 1,600W (사용자 지정)
DUAL_BOARDS_PER_MODULE = 10  # 10 Dual 기판 = 1 모듈

# Starlink급 경량 설계 기준 (kg/m²)
SOLAR_PANEL_DENSITY = 1.5   # 롤아웃 태양전지판
RADIATOR_DENSITY = 2.0      # 경량 방열판
BATTERY_ENERGY_DENSITY = 250  # Wh/kg (Li-ion)

st.set_page_config(page_title="🛰️ 우주 데이터센터", page_icon="🛰️", layout="wide")

# CSS - 제목 상단 여백 충분히 확보
st.markdown("""
<style>
    .block-container {padding-top:2.5rem !important; padding-bottom:0;}
    .main-header {font-size:1.6rem;font-weight:bold;color:#1E3A8A;text-align:center;
        padding:0.5rem;background:linear-gradient(90deg,#E0E7FF,#C7D2FE);
        border-radius:8px;margin:0 0 0.5rem 0;}
    div[data-testid="stMetric"] {padding:0;margin:0;}
    div[data-testid="stMetric"] label {font-size:0.7rem !important;}
    div[data-testid="stMetric"] [data-testid="stMetricValue"] {font-size:0.95rem !important;}
    h1,h2,h3,h4,h5 {margin:0.2rem 0 0.1rem 0 !important;padding:0 !important;}
    .stTabs [data-baseweb="tab"] {height:34px;padding:4px 10px;font-size:0.85rem;}
    p,.stMarkdown {margin-bottom:0.1rem !important;}
    .stAlert {padding:0.25rem !important;margin:0.1rem 0 !important;}
    .small {font-size:0.75rem;color:#666;}
    hr {margin:0.2rem 0 !important;}
    .stSlider,.stNumberInput,.stSelectbox {margin-bottom:0.2rem;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="main-header">🛰️ 우주 데이터센터 예비설계 시뮬레이터</div>', unsafe_allow_html=True)

if 'design_params' not in st.session_state:
    st.session_state.design_params = {}

# =============================================================================
# ORBITAL FUNCTIONS
# =============================================================================

def calc_sso_inclination(alt_km):
    a = EARTH_RADIUS_KM + alt_km
    n = np.sqrt(EARTH_MU / a**3)
    cos_i = -1.991e-7 * a**2 / (1.5 * n * J2 * EARTH_RADIUS_KM**2)
    return np.degrees(np.arccos(np.clip(cos_i, -1, 1)))

def calc_beta_angle(inc_deg, sun_dec_deg, is_ddsso=False):
    i, delta = np.radians(inc_deg), np.radians(sun_dec_deg)
    if is_ddsso:
        sin_beta = np.sin(delta) * np.cos(i) + np.cos(delta) * np.sin(i)
    else:
        sin_beta = np.sin(np.radians(abs(inc_deg - abs(sun_dec_deg))))
    return np.degrees(np.arcsin(np.clip(abs(sin_beta), 0, 1)))

def calc_eclipse(alt_km, beta_deg, period_min):
    r, R = EARTH_RADIUS_KM + alt_km, EARTH_RADIUS_KM
    rho_deg = np.degrees(np.arcsin(R / r))
    if abs(beta_deg) >= rho_deg:
        return 0, rho_deg
    beta = np.radians(beta_deg)
    term = R**2 - (r * np.sin(beta))**2
    if term <= 0 or np.cos(beta) <= 0:
        return 0, rho_deg
    sin_ecl = np.sqrt(term) / (r * np.cos(beta))
    return (period_min / np.pi) * np.arcsin(np.clip(sin_ecl, 0, 1)), rho_deg

def calc_orbital_params(alt_km, inc_deg, is_ddsso=False):
    r = EARTH_RADIUS_KM + alt_km
    vel = np.sqrt(EARTH_MU / r)
    period = 2 * np.pi * np.sqrt(r**3 / EARTH_MU) / 60
    lat_min = (alt_km / SPEED_OF_LIGHT) * 1000
    lat_max = (np.sqrt(r**2 - EARTH_RADIUS_KM**2) / SPEED_OF_LIGHT) * 1000
    
    ecl_data = {}
    for season, dec in [('춘추분', 0), ('하지', OBLIQUITY), ('동지', -OBLIQUITY)]:
        beta = calc_beta_angle(inc_deg, dec, is_ddsso)
        ecl, crit = calc_eclipse(alt_km, beta, period)
        ecl_data[season] = {'beta': beta, 'eclipse': ecl, 'critical': crit}
    
    ecl_times = [v['eclipse'] for v in ecl_data.values()]
    return {
        'radius': r, 'velocity': vel, 'period': period,
        'lat_min': lat_min, 'lat_max': lat_max,
        'ecl_data': ecl_data, 'max_ecl': max(ecl_times),
        'crit_beta': ecl_data['춘추분']['critical']
    }

def create_orbit_3d(alt_km, inc_deg):
    r, inc = EARTH_RADIUS_KM + alt_km, np.radians(inc_deg)
    t = np.linspace(0, 2*np.pi, 80)
    xo, yo, zo = r*np.cos(t), r*np.sin(t)*np.cos(inc), r*np.sin(t)*np.sin(inc)
    
    u, v = np.linspace(0, 2*np.pi, 30), np.linspace(0, np.pi, 30)
    xe = EARTH_RADIUS_KM * np.outer(np.cos(u), np.sin(v))
    ye = EARTH_RADIUS_KM * np.outer(np.sin(u), np.sin(v))
    ze = EARTH_RADIUS_KM * np.outer(np.ones(30), np.cos(v))
    
    fig = go.Figure()
    fig.add_trace(go.Surface(x=xe, y=ye, z=ze, colorscale='Blues', opacity=0.8, showscale=False))
    fig.add_trace(go.Scatter3d(x=xo, y=yo, z=zo, mode='lines', line=dict(color='red', width=4)))
    fig.add_trace(go.Scatter3d(x=[xo[0]], y=[yo[0]], z=[zo[0]], mode='markers',
                                marker=dict(size=5, color='yellow')))
    fig.update_layout(
        title=dict(text=f'🛰️ {alt_km}km / {inc_deg:.1f}°', font=dict(size=12, color='#1E3A8A')),
        scene=dict(aspectmode='data', bgcolor='#0d1117',
            xaxis=dict(title=dict(text='X(km)', font=dict(color='#58a6ff', size=10)),
                       tickfont=dict(color='#8b949e', size=8), gridcolor='#30363d', showbackground=True, backgroundcolor='#161b22'),
            yaxis=dict(title=dict(text='Y(km)', font=dict(color='#58a6ff', size=10)),
                       tickfont=dict(color='#8b949e', size=8), gridcolor='#30363d', showbackground=True, backgroundcolor='#161b22'),
            zaxis=dict(title=dict(text='Z(km)', font=dict(color='#58a6ff', size=10)),
                       tickfont=dict(color='#8b949e', size=8), gridcolor='#30363d', showbackground=True, backgroundcolor='#161b22')),
        paper_bgcolor='rgba(0,0,0,0)', height=420, margin=dict(l=0,r=0,t=30,b=0))
    return fig

# =============================================================================
# POWER & MASS FUNCTIONS (Starlink-class)
# =============================================================================

def calc_solar_panel(power_kw, efficiency=0.30, eclipse_frac=0.35):
    """Starlink급 태양전지판 계산"""
    required_w = power_kw * 1000 / (1 - eclipse_frac) / 0.9  # 일식+배터리 효율
    area = required_w / (SOLAR_CONSTANT * efficiency * 0.85)  # 성능저하 고려
    mass = area * SOLAR_PANEL_DENSITY
    return {'area': area, 'mass': mass, 'peak_kw': SOLAR_CONSTANT * efficiency * area / 1000}

def calc_radiator(power_kw, temp_k=300):
    """Starlink급 방열판 계산"""
    rate = 0.9 * STEFAN_BOLTZMANN * (temp_k**4 - 3**4)
    area = power_kw * 1000 / rate
    mass = area * RADIATOR_DENSITY
    return {'area': area, 'mass': mass, 'rate': rate}

def calc_mass_budget(dual_boards, panel_area, radiator_area, period_min, max_eclipse_min):
    """
    Starlink급 경량 질량 예산
    
    구조:
    - 1 기판: 1 CPU(300W) + 2 GPU(1000W) = ~1kg
    - Dual 기판: 2 기판 + 히트파이프 + thermal paste = 2.5kg
    - 1 모듈: 10 Dual 기판 + 방사선 차폐 = 25kg + 5kg 차폐
    """
    total_power_kw = dual_boards * DUAL_BOARD_POWER_W / 1000
    modules = math.ceil(dual_boards / DUAL_BOARDS_PER_MODULE)
    
    # 컴퓨팅 페이로드
    dual_board_mass = 2.5  # kg (2 기판 + 히트파이프)
    shielding_per_module = 5  # kg (방사선 차폐)
    compute_mass = dual_boards * dual_board_mass + modules * shielding_per_module
    
    # 태양전지판 (Starlink: ~1.5 kg/m²)
    solar_mass = panel_area * SOLAR_PANEL_DENSITY
    
    # 배터리 (일식 시간 동안 전력 공급)
    eclipse_hours = max_eclipse_min / 60
    battery_wh = total_power_kw * 1000 * eclipse_hours * 1.2  # 20% 마진
    battery_mass = battery_wh / BATTERY_ENERGY_DENSITY
    
    # 방열판 (Starlink: ~2 kg/m²)
    radiator_mass = radiator_area * RADIATOR_DENSITY
    
    # 전력분배 (Starlink급: 0.5 kg/kW)
    pcdu_mass = total_power_kw * 0.5
    
    # 서브시스템 합계
    subsystem_total = compute_mass + solar_mass + battery_mass + radiator_mass + pcdu_mass
    
    # 구조체 (Starlink급: 8%)
    structure_mass = subsystem_total * 0.08
    
    # ADCS (Starlink급: 경량 반작용휠)
    adcs_mass = 3 + total_power_kw * 0.1
    
    # 통신 (Starlink급: 페이즈드 어레이)
    comm_mass = 5 + total_power_kw * 0.2
    
    # OBC
    obc_mass = 2
    
    # 추진 (Starlink: 크립톤 이온추진)
    prop_mass = 5 + subsystem_total * 0.02
    
    # 하네스 (Starlink급: 3%)
    harness_mass = subsystem_total * 0.03
    
    dry_mass = (compute_mass + solar_mass + battery_mass + radiator_mass + 
                pcdu_mass + structure_mass + adcs_mass + comm_mass + obc_mass + 
                prop_mass + harness_mass)
    
    # 추진제 (5년 운용)
    propellant_mass = dry_mass * 0.03
    
    wet_mass = dry_mass + propellant_mass
    total_with_margin = wet_mass * 1.15  # 15% 마진
    
    return {
        'dual_boards': dual_boards,
        'modules': modules,
        'total_power_kw': total_power_kw,
        'compute': compute_mass,
        'solar': solar_mass,
        'battery': battery_mass,
        'radiator': radiator_mass,
        'pcdu': pcdu_mass,
        'structure': structure_mass,
        'adcs': adcs_mass,
        'comm': comm_mass,
        'obc': obc_mass,
        'prop': prop_mass,
        'harness': harness_mass,
        'propellant': propellant_mass,
        'dry': dry_mass,
        'wet': wet_mass,
        'total': total_with_margin
    }

# =============================================================================
# MAIN APP
# =============================================================================

tabs = st.tabs(["🌍 궤도", "🖥️ 컴퓨팅/전력", "📊 질량예산", "🔧 연동"])

# TAB 1: ORBIT
with tabs[0]:
    c1, c2 = st.columns([1, 2])
    
    with c1:
        st.markdown("##### 📝 궤도")
        orbit_mode = st.radio("유형", ["사용자정의", "Dawn-Dusk SSO"], horizontal=True, label_visibility="collapsed")
        is_ddsso = (orbit_mode == "Dawn-Dusk SSO")
        
        altitude = st.select_slider("고도(km)", list(range(600, 5001, 100)), 800)
        
        if is_ddsso:
            inclination = calc_sso_inclination(altitude)
            st.info(f"🌞 SSO: **{inclination:.1f}°**")
        else:
            inclination = st.slider("경사각(°)", 0.0, 180.0, 53.0, 0.5)
        
        orb = calc_orbital_params(altitude, inclination, is_ddsso)
        
        st.markdown("##### 📊 파라미터")
        m1, m2 = st.columns(2)
        m1.metric("속도", f"{orb['velocity']:.2f} km/s")
        m2.metric("주기", f"{orb['period']:.1f} 분")
        m3, m4 = st.columns(2)
        m3.metric("지연↓", f"{orb['lat_min']:.1f} ms")
        m4.metric("지연→", f"{orb['lat_max']:.1f} ms")
        
        st.markdown("##### 🌑 일식")
        ecl = orb['ecl_data']
        e1, e2 = st.columns(2)
        eq = ecl['춘추분']
        sol = ecl['하지'] if ecl['하지']['eclipse'] >= ecl['동지']['eclipse'] else ecl['동지']
        
        if eq['eclipse'] > 0:
            e1.warning(f"춘추분 β{eq['beta']:.0f}°→{eq['eclipse']:.1f}분")
        else:
            e1.success(f"춘추분 β{eq['beta']:.0f}°→없음")
        if sol['eclipse'] > 0:
            e2.warning(f"동하지 β{sol['beta']:.0f}°→{sol['eclipse']:.1f}분")
        else:
            e2.success(f"동하지 β{sol['beta']:.0f}°→없음")
    
    with c2:
        st.markdown("##### 🌐 궤도 시각화")
        st.plotly_chart(create_orbit_3d(altitude, inclination), use_container_width=True)
        
        oc = "LEO" if altitude < 2000 else "MEO" if altitude < 35786 else "GEO"
        rad = "낮음" if altitude < 1000 else "중간" if altitude < 2000 else "높음"
        i1, i2, i3 = st.columns(3)
        i1.info(f"**{oc}** {orb['radius']:.0f}km")
        i2.info(f"임계β {orb['crit_beta']:.1f}°")
        i3.warning(f"방사선: {rad}")
    
    eclipse_frac = orb['max_ecl'] / orb['period'] if orb['period'] > 0 else 0.35
    st.session_state.design_params.update({
        'altitude': altitude, 'inclination': inclination,
        'period': orb['period'], 'max_eclipse': orb['max_ecl'], 'eclipse_frac': eclipse_frac
    })

# TAB 2: COMPUTING & POWER
with tabs[1]:
    st.markdown("##### 🖥️ 컴퓨팅 모듈 구성")
    st.caption(f"기판 구성: {BOARD_CONFIG} | Dual기판: 2기판+히트파이프 = **{DUAL_BOARD_POWER_W}W** | 모듈: 10 Dual기판+차폐")
    
    c1, c2, c3 = st.columns([1,1,1])
    with c1:
        dual_boards = st.number_input("Dual 기판 수", 1, 200, 20, 1)
    with c2:
        modules = math.ceil(dual_boards / DUAL_BOARDS_PER_MODULE)
        st.metric("모듈 수", f"{modules}")
    with c3:
        total_power = dual_boards * DUAL_BOARD_POWER_W / 1000
        st.metric("총 전력", f"{total_power:.1f} kW")
    
    st.markdown("---")
    
    p = st.session_state.design_params
    eclipse_frac = p.get('eclipse_frac', 0.35)
    period = p.get('period', 100)
    max_ecl = p.get('max_eclipse', 35)
    
    c1, c2 = st.columns(2)
    
    with c1:
        st.markdown("##### ☀️ 태양전지판 (Starlink급)")
        eff = st.slider("효율(%)", 20, 45, 32) / 100
        solar = calc_solar_panel(total_power, eff, eclipse_frac)
        st.metric("면적", f"{solar['area']:.1f} m²")
        st.caption(f"질량: {solar['mass']:.1f}kg | 피크: {solar['peak_kw']:.1f}kW")
    
    with c2:
        st.markdown("##### 🧊 방열판 (Starlink급)")
        temp = st.slider("온도(K)", 280, 320, 300)
        radiator = calc_radiator(total_power, temp)
        st.metric("면적", f"{radiator['area']:.1f} m²")
        st.caption(f"질량: {radiator['mass']:.1f}kg | 복사: {radiator['rate']:.0f}W/m²")
    
    st.session_state.design_params.update({
        'dual_boards': dual_boards, 'modules': modules, 'total_power': total_power,
        'panel_area': solar['area'], 'panel_mass': solar['mass'],
        'radiator_area': radiator['area'], 'radiator_mass': radiator['mass']
    })

# TAB 3: MASS BUDGET
with tabs[2]:
    p = st.session_state.design_params
    db = p.get('dual_boards', 20)
    pa = p.get('panel_area', 50)
    ra = p.get('radiator_area', 30)
    period = p.get('period', 100)
    max_ecl = p.get('max_eclipse', 35)
    
    mass = calc_mass_budget(db, pa, ra, period, max_ecl)
    
    c1, c2, c3 = st.columns([1, 1, 1.2])
    
    with c1:
        st.markdown("##### ⚖️ 페이로드")
        st.text(f"컴퓨팅:    {mass['compute']:.0f} kg")
        st.text(f"  └ {mass['dual_boards']} Dual기판")
        st.text(f"  └ {mass['modules']} 모듈(차폐)")
        st.markdown("##### ⚖️ 전력계통")
        st.text(f"태양전지:  {mass['solar']:.0f} kg")
        st.text(f"배터리:    {mass['battery']:.0f} kg")
        st.text(f"PCDU:      {mass['pcdu']:.0f} kg")
    
    with c2:
        st.markdown("##### ⚖️ 열제어")
        st.text(f"방열판:    {mass['radiator']:.0f} kg")
        st.markdown("##### ⚖️ 버스")
        st.text(f"구조체:    {mass['structure']:.0f} kg")
        st.text(f"ADCS:      {mass['adcs']:.0f} kg")
        st.text(f"통신:      {mass['comm']:.0f} kg")
        st.text(f"OBC:       {mass['obc']:.0f} kg")
        st.text(f"추진:      {mass['prop']:.0f} kg")
        st.text(f"하네스:    {mass['harness']:.0f} kg")
    
    with c3:
        st.markdown("##### 📊 분포")
        labels = ['컴퓨팅', '태양전지', '배터리', '방열판', '구조/ADCS', '기타']
        values = [mass['compute'], mass['solar'], mass['battery'], mass['radiator'],
                  mass['structure']+mass['adcs'], mass['comm']+mass['obc']+mass['prop']+mass['harness']+mass['pcdu']]
        fig = go.Figure(data=[go.Pie(labels=labels, values=values, hole=0.4, textinfo='percent+label')])
        fig.update_layout(height=200, margin=dict(l=0,r=0,t=5,b=0), showlegend=False,
                          font=dict(size=10))
        st.plotly_chart(fig, use_container_width=True)
    
    st.markdown("---")
    s1, s2, s3, s4, s5 = st.columns(5)
    s1.metric("전력", f"{mass['total_power_kw']:.1f}kW")
    s2.metric("태양전지", f"{pa:.0f}m²")
    s3.metric("방열판", f"{ra:.0f}m²")
    s4.metric("건조질량", f"{mass['dry']:.0f}kg")
    s5.metric("총질량", f"{mass['total']:.0f}kg")
    
    # Starlink 비교
    starlink_mass = 260
    st.caption(f"📡 참고: Starlink v1.5 = {starlink_mass}kg | 현재 설계 = {mass['total']:.0f}kg")
    
    st.session_state.design_params['total_mass'] = mass['total']

# TAB 4: INTEGRATION
with tabs[3]:
    t1, t2 = st.tabs(["Valispace", "GMAT"])
    
    with t1:
        st.markdown("##### 📊 Valispace")
        p = st.session_state.design_params
        data = json.dumps({
            "project": "Space_Datacenter_v3",
            "dual_boards": p.get('dual_boards', 0),
            "modules": p.get('modules', 0),
            "total_power_kw": p.get('total_power', 0),
            "panel_area_m2": p.get('panel_area', 0),
            "radiator_area_m2": p.get('radiator_area', 0),
            "total_mass_kg": p.get('total_mass', 0)
        }, indent=2)
        st.code(data, language="json")
        st.download_button("📥 JSON", data, "valispace.json")
    
    with t2:
        st.markdown("##### 🚀 GMAT")
        p = st.session_state.design_params
        script = f"""%% GMAT: SpaceDatacenter
Create Spacecraft SC;
GMAT SC.SMA = {EARTH_RADIUS_KM + p.get('altitude', 800)};
GMAT SC.INC = {p.get('inclination', 98):.2f};
GMAT SC.DryMass = {p.get('total_mass', 500):.0f};
BeginMissionSequence;
Propagate DefaultProp(SC) {{SC.ElapsedDays = 1}};
"""
        st.code(script)
        st.download_button("📥 Script", script, "mission.script")

st.caption("🛰️ Space Datacenter Simulator v3.0 | Starlink-class Design")
