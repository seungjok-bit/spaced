# 🛰️ 우주 데이터센터 예비설계 시뮬레이터
## Space Datacenter Preliminary Design Simulator v3.0

Starlink급 경량 설계 기준의 우주 데이터센터 예비설계 도구입니다.

## 🚀 주요 기능

### 궤도 설계
- Dawn-Dusk SSO (태양동기궤도) 지원
- 계절별 일식 분석 (춘추분/동하지)
- 3D 궤도 시각화

### 컴퓨팅 모듈
- Dual 기판 기반 설계 (1,600W/기판)
- 모듈별 방사선 차폐
- CPU + GPU 통합 열관리

### Starlink급 경량 설계
- 태양전지판: 1.5 kg/m²
- 방열판: 2 kg/m²
- 배터리: 250 Wh/kg

### 외부 연동
- NASA GMAT 스크립트 생성
- Valispace API 데이터 내보내기

## 📦 설치 및 실행

```bash
pip install -r requirements.txt
streamlit run app.py
```

## 🌐 온라인 데모
[Streamlit Cloud에서 실행](https://your-app.streamlit.app)

## 📄 라이선스
MIT License
