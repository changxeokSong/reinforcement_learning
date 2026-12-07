# LaserMission

**레이저 회피 환경에서 강화학습 정책의 성능과 일반화 분석**

Unity 6와 ML-Agents로 만든 레이저 회피 환경에서 PPO·Double DQN·Discrete SAC를 구현해 학습하고 비교했다. 아래 내용은 발표 자료의 순서를 따른다.

## Problem & Goal

**새로운 배치에서도 10단계를 연속으로 통과할 수 있는가?**

1. 장애물의 위치뿐 아니라 움직임과 활성 시간을 고려해 이동 시점을 결정해야 한다.
2. 환경 스텝을 맞춘 비교에서 알고리즘과 학습 설정의 영향을 확인한다.
3. Level별 평균 성공률과 캠페인 완주율을 함께 측정하고, 남은 실패를 단계별로 분석한다.
4. 모방학습과 실행 시 충돌 예측이 더하는 효과를 정책 단독 성능과 구분한다.

## 환경 구성

- Unity 6와 ML-Agents를 연결한 1인 회피 환경
- 1~10단계와 레이저가 없는 검증용 0단계
- 결정 간격 0.1초, 내부 시뮬레이션 간격 0.02초
- 금고 도착 시 성공, 충돌 또는 20초 경과 시 실패
- 최종 비교: 레이저 배치를 무작위로 생성해 새로운 환경에 대한 일반화 성능을 측정

### 관측 및 전처리

| 구성 | 차원 | 주요 정보 |
| --- | ---: | --- |
| 에이전트와 진행 상태 | 11 | 위치, 속도, 접지, 자세 타이머, 시간, 단계, 목표 거리 |
| 레이저 특징 | 5 × 11 | 종류, 상대 위치, 높이, 움직임, 활성 상태 |
| 합계 | 66 | 진행 방향을 기준으로 레이저 순서 결정 |

위치·시간 등의 크기를 정규화하고, 부족한 레이저 슬롯은 0으로 채운다. 전체 레이저와 운동 파라미터를 모두 제공하지 않으므로 정책 입력은 부분 관측이다.

### Action & Reward

- 27개 이산 행동으로 이동과 자세를 함께 선택: [좌, 우, 정지] 3가지 × [전, 후, 정지] 3가지 × [기본, 점프, 슬라이딩] 3가지
- rₜ = r종료 − 0.01 + 0.5 × (zₜ₊₁ − zₜ) / 17.1
- 종료 보상: 도착 +1, 충돌·게임 시간 초과 −1, 그 외 0
- 20초 제한은 과제의 실패 조건이며, 외부 중단과 구분해 처리한다.
- 주요 실험은 시간 비용과 전진 보상을 포함한 dense reward를 사용한다.

### 구현 및 검증

| 구성 요소 | 구현 및 점검 내용 |
| --- | --- |
| Unity 환경 | 이동·충돌, 관측 생성, 배치 생성, 화면 표시 분리 |
| Python 연결 | 종료 관측 보존, 준비 에피소드 제외, 방별 첫 완료 집계 |
| 알고리즘 | PPO·Double DQN·이산 SAC 갱신 코드와 저장 정책 |
| 재현성 | 빌드 지문, 설정 파일, 학습 로그, 체크포인트 기록 |

보상·종료 조건 검사와 동일 배치 평가의 회귀 검사 코드는 [`tests/`](tests)에 있다.

## 비교 알고리즘

| 방법 | 정책 및 갱신 | 선택 이유 |
| --- | --- | --- |
| PPO | 범주형 정책, GAE, clipped surrogate | 최근 롤아웃으로 정책을 직접 개선 |
| Double DQN | online 선택 / target 평가, replay, ε-greedy | 이산 행동의 가치 기반 기준선 |
| 이산 SAC | 범주형 정책, twin Q, 엔트로피 조절 | 데이터 재사용과 확률적 탐색 비교 |

Double DQN은 기존 DQN의 Q-value 과대추정 문제를 완화하기 위한 가치 기반 알고리즘으로, PPO 및 SAC와의 성능 비교를 위해 사용했다. 구현은 [`algos/`](algos)에 있다.

### 학습 설정

| 항목 | PPO | Double DQN / 이산 SAC |
| --- | --- | --- |
| 공통 조건 | 관측 66, 행동 27, γ = 0.99 | 은닉층 128 × 2, 학습 방 16개 |
| 기본 학습률 | 3 × 10⁻⁴ | 3 × 10⁻⁴ |
| 데이터와 갱신 | 256 × 16 롤아웃, epoch 4 | replay 500,000, batch 128 |
| 주요 계수 | GAE 0.95, clip 0.2, entropy 0.01 | target τ = 0.005, 갱신 간격 16 |
| 최종 선택 | 초기 학습률 10⁻³ | SAC 갱신 간격 4 |

학습은 CPU(i7-13700KF, RAM 64GB)에서 실행했다. SAC는 gradient norm 10, 목표값 ±3을 사용했다. 목표값 제한은 경험적 안정화 설정이다.

## 평가 방법

- **단계 평균**: 1~10단계를 각각 시작해 성공률을 구한 뒤 동일 비중으로 평균
- **캠페인 완주율**: 1단계부터 순서대로 진행해 10단계까지 완료한 비율. 기본 조건은 단계당 최대 3회 시도이며, 첫 시도 평가는 별도로 표시
- **기본 알고리즘 비교**: 5개 학습 Seed(0~4)에서 반복 학습하여 평균 성능 비교
- **튜닝 효과 검증**: Seed 0~2에서 하이퍼파라미터를 탐색하고, Seed 3~7에서 성능 개선 여부를 재확인
- **결과의 신뢰성**: 독립적으로 학습한 5개 모델의 평가 결과로 평균과 95% 신뢰구간 산출

평가에는 학습에 쓰지 않은 환경 시드를 사용했다.

## 결과

### 기본 강화학습 알고리즘 성능 비교

| 알고리즘 | 무작위 레벨 | 고정 커리큘럼 |
| --- | ---: | ---: |
| PPO | 7.32 ± 1.43% | 13.15 ± 5.37% |
| 이산 SAC | 9.17 ± 3.62% | 13.64 ± 5.39% |
| Double DQN | 1.70 ± 2.01% | 1.28 ± 1.89% |

각 알고리즘을 약 1M 환경 스텝 동안 학습하고 5개 학습 시드의 평균 성공률을 측정했다. 충돌 예측 보조 기능을 제외하여 강화학습 정책 자체의 성능을 평가했다. 고정 커리큘럼 학습에서 PPO와 SAC의 평균 성공률이 향상되었으며, SAC가 가장 높은 평균 성능을 기록했다. [상세 결과](docs/results.md#최종-빌드-비교를-seed-5개로-확장)

### 하이퍼파라미터 최적화 및 성능 검증

- **탐색 H**: 32개 설정(PPO 14개, Double DQN 10개, SAC 8개)을 학습 시드 0·1·2에서 비교. 탐색 자체는 총 96회. 학습률, 할인율, 갱신 빈도, 네트워크 크기 등을 변경했다.
- **확인 C**: 선택한 3개 설정을 새 시드 3~7에서 기준 설정과 다시 학습하고, 다중 비교를 고려해 통계적 유의성을 평가했다.

| 선택한 변경 | 기준 대비 개선 | 튜닝 후 단계 평균 | Holm 보정 |
| --- | ---: | ---: | --- |
| PPO 학습률 10⁻³ | +7.6 ± 5.2%p | 18.3 ± 0.6% | p = 0.031 |
| SAC 갱신 간격 4 | +22.3 ± 5.3%p | 33.3 ± 1.3% | p = 0.0009 |
| DQN 조합 설정 | +2.8 ± 5.3%p | 4.9 ± 4.4% | 개선 불확실 |

동일한 1M 환경 스텝, 새 학습 시드 5개에서 비교했다. [탐색](docs/results.md#하이퍼파라미터-탐색-h) · [확인](docs/results.md#새-seed로-확인-c)

### 학습 설정별 성공 및 실패 유형 분석

| 설정 | 성공 | 충돌 | 시간 초과 |
| --- | ---: | ---: | ---: |
| PPO 기본 | 12.7% | 87.3% | 0.0% |
| SAC 기본 | 15.5% | 45.6% | 38.9% |
| SAC 갱신 4배 | 34.1% | 55.3% | 10.5% |
| Double DQN 기본 | 1.1% | 57.5% | 41.4% |
| PPO γ = 0.95 | 0.0% | 6.8% | 93.2% |

PPO 기본 설정은 전체 평가의 87.3%가 충돌로 종료되었고 시간 초과는 없었다. SAC는 갱신 간격 조정 후 성공률이 15.5%에서 34.1%로 오르고 시간 초과 비율은 38.9%에서 10.5%로 줄었다. PPO의 할인율을 0.95로 낮추면 시간 초과 비율이 93.2%로 늘어, 학습 설정에 따라 종료 유형이 크게 달라졌다. [상세 결과](docs/results.md#실패-방식-할인율과-dqn)

### 학습 예산 확대에 따른 성능 비교

PPO의 학습 규모를 약 16.8M에서 50.3M steps로 확대하자 단계 평균 성공률이 47.7%에서 78.9%로 31.2%p 올랐다. 각 실험은 5개 학습 시드를 사용했다. [상세 결과](docs/results.md#더-긴-학습과-실행-시-충돌-예측-l2)

![같은 스텝·같은 시간 학습 곡선. 범례의 1,600만·4,800만·420만은 16.8M·50.3M·4.2M 스텝](docs/figures/laser_tuned_curves.png)

### PPO의 학습 시드별 캠페인 완주율

| 학습 시드 | 3 | 4 | 5 | 6 | 7 | 합계 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| PPO 단독 완주 | 17/200 (8.5%) | 119/200 (59.5%) | 128/200 (64.0%) | 94/200 (47.0%) | 82/200 (41.0%) | 440/1,000 (44.0%) |

장기 학습한 PPO는 총 1,000회 평가에서 44.0%(440회)의 캠페인 완주율을 기록했다. 동일한 학습 설정에서도 시드별 완주율은 8.5~64.0%로 차이가 컸다. 전체 캠페인 실패 560건 중 453건(80.9%)이 6단계에서 발생해 해당 구간이 주요 성능 병목이었다.

### 충돌 예측 기반 행동 선택

학습된 PPO에 충돌 예측 기능을 추가해 위험한 행동을 사전에 막는다.

- **미래 행동 예측**: 실행 가능한 27개 행동에 대해 향후 0.2초 동안의 이동과 충돌 가능성을 모사
- **위험 행동 제외**: 레이저 충돌이 예상되는 행동을 제외하고 안전하게 이동할 수 있는 행동을 탐색
- **최종 행동 선택**: 남은 행동 중 PPO가 가장 높은 점수를 준 행동을 실행
- **기존 모델 유지**: PPO를 재학습하지 않고 실행 단계에서 충돌 예측 기능만 추가

### 충돌 예측 적용에 따른 PPO 성능 개선

| 평가 지표 | PPO 단독 | PPO + 0.2초 예측 |
| --- | ---: | ---: |
| 단계 평균 성공률 | 79.4 ± 9.8% | 97.5 ± 1.0% |
| 6단계 단독 성공률 | 19.3% | 91.0% |
| 10단계 캠페인 완주 | 440 / 1,000 (44.0%) | **1,000 / 1,000 (100.0%)** |

충돌 예측을 적용하자 단계 평균 성공률이 79.4%에서 97.5%로, 가장 낮았던 6단계 성공률이 19.3%에서 91.0%로 올랐다. 10단계 캠페인은 평가한 1,000회를 모두 완주했다. [상세 결과](docs/results.md#더-긴-학습과-실행-시-충돌-예측-l2) · [평가 코드](laser/pure_rl_safety.py)

### 모방학습 확장

단계별 전문가의 행동을 학생 정책 하나에 모으는 별도 실험이다.

- **Behavior Cloning**: 교사가 방문한 상태와 행동으로 학생을 지도학습
- **DAgger**: 학생이 실제로 방문한 상태에서 교사의 행동을 추가 수집
- 학생 크기와 데이터 수집·갱신 예산을 맞춘 비교를 별도로 수행하고, 고정 배치의 높은 완주율이 새 배치에서도 유지되는지 확인
- 교사 학습과 시범 수집 비용은 순수 RL 학습 예산에 추가로 발생

| 학생 은닉층 너비 | BC | DAgger | 평균 차이 |
| --- | ---: | ---: | ---: |
| 64 | 48.9 ± 2.9% | 60.4 ± 3.0% | +11.5%p |
| 256 | 68.5 ± 3.7% | 71.2 ± 2.7% | +2.7%p |

은닉층 64에서는 DAgger가 BC보다 11.5%p 높았다. 256으로 키우면 BC 68.5%, DAgger 71.2%였다. 두 방법 모두 모델이 커지면 성공률이 올랐고, 작은 모델에서 DAgger의 개선 폭이 더 컸다. [상세 결과](docs/results.md#새-배치에서-학생-증류-dagger가-bc보다-낫다) · [코드](laser/imitation.py)

### 6단계 집중 학습에 따른 PPO 성능 개선

| 평가 지표 | 추가 학습 전 | 2.1M steps 추가 학습 후 |
| --- | ---: | ---: |
| 6단계 단독 성공률 | 17.5% | 26.8% |
| 캠페인 완주 | 41.0% | 51.6% |

기존 PPO 모델에서 6단계에 집중한 추가 학습(약 2.1M steps)을 수행했다. 6단계 성공률은 17.5%에서 26.8%로 9.3%p 올랐고 통계적으로 유의했다(Holm 보정 p = 0.0083). 10단계 캠페인 완주율도 41.0%에서 51.6%로 늘었다. [상세 결과](docs/results.md#충돌-예측-없이-6단계-추가-학습)

## Limitation

- **환경 구성의 제약**: 레이저의 위치와 움직임을 무작위로 생성하지만, 장애물 종류와 이동 규칙은 기존 시뮬레이터에 종속되어 있어 일반화 성능을 평가할 수 있는 환경 범위가 제한적이다.
- **관측 정보의 한계**: 고정된 66차원 관측 구조에서 최대 5개의 레이저 정보만 활용하므로, 장애물이 늘거나 복잡한 상황에서는 충분한 정보를 제공하기 어렵다.
- **충돌 예측의 시뮬레이터 의존성**: 충돌 예측에는 Unity 내부 상태와 이동·충돌 계산이 필요하므로, 실제 환경처럼 내부 정보를 직접 활용하기 어려운 상황에서는 적용이 제한된다.

## Conclusion

강화학습 정책과 충돌 예측 기법을 결합하여, 복잡한 레이저 회피 환경에서도 높은 성공률과 안정적인 연속 수행 성능을 달성했다.

- **강화학습 환경 및 알고리즘 구현**: Unity 기반 10단계 레이저 회피 환경을 구축하고 PPO·Double DQN·Discrete SAC의 학습 성능을 비교했다.
- **하이퍼파라미터 최적화**: 32개 학습 설정을 탐색하고 독립적인 학습 시드에서 검증해 PPO +7.6%p, SAC +22.3%p의 단계 평균 성공률 개선을 확인했다.
- **장기 학습 및 취약 구간 개선**: 장기 PPO 학습에서 단계 평균 성공률 78.9%를 달성했고, 6단계 집중 추가 학습으로 해당 구간의 성공률을 17.5%에서 26.8%로 높였다.
- **충돌 예측 기반 성능 향상**: 동일한 PPO 모델에 충돌 예측을 결합해 단계 평균 성공률 97.5%, 10단계 캠페인 완주율 100%를 기록했다.

## 부록

### A. 실험 구성 및 학습 예산

| 실험 | 환경 스텝 / 시드 | 학습 시드 | 실험 목적 |
| --- | ---: | --- | --- |
| 기본 알고리즘 비교 | 1.05M | 0–4 | PPO · Double DQN · SAC 기본 성능 비교 |
| 하이퍼파라미터 탐색 | 1.05M | 0–2 | 32개 설정에서 개선 후보 선정 |
| 하이퍼파라미터 검증 | 1.05M | 3–7 | 새로운 학습 시드에서 개선 효과 확인 |
| PPO 확장 학습 I | 16.8M | 3–7 | 확장된 학습 예산에서 단계 성공률 측정 |
| PPO 확장 학습 II | 50.3M | 3–7 | 학습 예산 및 커리큘럼 확장 효과 분석 |
| SAC 확장 학습 | 4.2M | 3–7 | 학습 예산 확대에 따른 성능 분석 |

기본 비교·튜닝 검증은 1.05M(1,048,576) steps로 통제했고, 확장 학습은 별도 실험으로 구분했다. 문서의 "1,600만·4,800만·420만 스텝"은 각각 16 Mi·48 Mi·4 Mi 스텝을 뜻하며 위 표의 16.8M·50.3M·4.2M과 같다.

### B. 충돌 예측 길이에 따른 성능 비교

| 평가 조건 | 예측 0.2초 | 예측 0.3초 | 개선 폭 |
| --- | ---: | ---: | ---: |
| 기본 배치군 · 첫 시도 | 443/600 (73.8%) | 460/600 (76.7%) | +2.8%p |
| 새 배치군 · 첫 시도 | 456/600 (76.0%) | 476/600 (79.3%) | +3.3%p |
| 전체 · 첫 시도 | 899/1,200 (74.9%) | 936/1,200 (78.0%) | +3.1%p |
| 기본 배치군 · 최대 3회 | 599/600 (99.8%) | 599/600 (99.8%) | 변화 없음 |

동일한 시작 배치에서 6단계의 예측 길이만 0.2초와 0.3초로 바꿔 캠페인 완주율을 평가했다. DAgger 학생과 6단계 PPO 전문가를 고정한 조건이다. [상세 결과](docs/results.md#같은-캠페인-배치에서-6단계-예측-길이-비교)

### C. 충돌 예측 실패 사례의 경로 분석

| 항목 | 내용 |
| --- | --- |
| 실패 사례 선정 | 0.3초 예측 적용 후 실패한 배치 15건 (3개 학습 시드 × 5건) |
| 초기 상태 복원 | 실패 당시 배치·위치·시간 상태를 복원 |
| 경로 탐색 및 재생 | 빔 탐색으로 행동 경로를 찾은 후 실제 Unity 환경에서 실행 |
| 목표 도달 | 13 / 15건, 경로 탐색 후 실제 게임에서 목표 도달 |
| 경로 미발견 | 2건, 탐색 한도 내에서 경로를 찾지 못한 사례 |

실패 사례 중 일부는 통과 가능한 배치였으므로, 예측 범위와 행동 선택 방식에 개선 여지가 있다.

## Windows에서 실행하기

### 1. 저장소와 실행 파일 받기

~~~powershell
git clone https://github.com/changxeokSong/reinforcement_learning.git
cd reinforcement_learning
~~~

[Release v1.0](https://github.com/changxeokSong/reinforcement_learning/releases/tag/v1.0)에서 아래 ZIP을 받아 **저장소 루트에 풀고** `runs/` 폴더를 합친다.

| 목적 | 필요한 파일 |
| --- | --- |
| 직접 플레이 | [LaserMission_play_windows.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/LaserMission_play_windows.zip) |
| 학습된 정책 관전·평가 | [LaserMission_windows.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/LaserMission_windows.zip)와 [models_presentation.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/models_presentation.zip) |

### 2. 직접 플레이

~~~powershell
.\runs\laser_game_release\LaserMission.exe
~~~

1단계부터 시작하며, 시작과 재도전마다 새 배치가 생성된다. **WASD** 이동, **Space** 점프, **C** 슬라이딩, **R** 재도전, **Enter** 다음 단계. **V**나 **F1~F4**로 시점을 바꾼다.

### 3. 학습된 정책 관전

Python **3.10.11**을 설치하고 저장소 루트에서 실행한다. GPU는 필요 없다.

~~~powershell
py -3.10 -m venv .venv-unity
.venv-unity\Scripts\python -m pip install -r requirements-unity.txt --extra-index-url https://download.pytorch.org/whl/cpu

# 50.3M 스텝 PPO + 0.2초 충돌 예측으로 1~10단계 캠페인 관전
.venv-unity\Scripts\python -m laser.watch runs/laser/long2/ppo_tuned_48m_seed3/model.pt --campaign --procedural --level6-design 2 --build runs/laser_refactor_release/LaserMission.exe --safety-horizon 2 --safety-levels 4 5 6 7 9 10 --view chase
~~~

같은 명령에서 `--safety-horizon 2 --safety-levels 4 5 6 7 9 10`을 빼면 충돌 예측 없이 학습된 PPO만 관전한다. 성공한 단계 다음으로 넘어가며, 마지막 단계를 통과하면 터미널에 `MISSION COMPLETE`가 출력된다.

### 4. 결과 재현

| 결과 | 명령 |
| --- | --- |
| PPO 단독과 충돌 예측 (시드 3~7, 단계별 200판 + 캠페인 200회) | `.venv-unity\Scripts\python -m laser.pure_rl_safety --groups ppo_48m --out runs/results/laser/pure_rl_safety_ppo48.json` |
| 6단계 추가 학습 전후 비교 | `.venv-unity\Scripts\python -m laser.level6_finetune_eval --finetuned-dir l6_ppo48_finetune_2m --eval-seed-base 142000 --out runs/results/laser/level6_finetune_2m.json` |
| 동일 배치 예측 길이 비교 (부록) | [LaserMission_windows_paired_eval.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/LaserMission_windows_paired_eval.zip)을 풀고 [재현 절차](docs/laser.md#동일-배치-6단계-후속-평가) 실행 |
| 학습부터 다시 (기본 비교·탐색·확인·장기 학습) | [실험 명령](docs/laser.md#리팩토링-빌드와-전체-재학습) · [하이퍼파라미터 실험](laser/experiments.py) |

평가는 학습에 쓰지 않은 환경 시드를 사용한다. 저장된 평가 기록은 [results_raw.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/results_raw.zip)의 `runs/results/laser/`에 있다.

## 학습된 모델

모든 모델과 실행 파일은 [Release v1.0](https://github.com/changxeokSong/reinforcement_learning/releases/tag/v1.0)에 있다. ZIP을 저장소 루트에 풀면 아래 경로에 놓인다. 모델 파일은 PyTorch 체크포인트(`.pt`)이며 `algos.common.load_policy`로 불러온다.

| 파일 | 내용 | 압축을 푼 위치 |
| --- | --- | --- |
| [models_presentation.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/models_presentation.zip) | 발표 결과의 모델 46개: 튜닝 확인 실험(PPO·SAC·DQN, 시드 3~7), PPO 16.8M·50.3M, SAC 4.2M, 6단계 추가 학습 PPO(0.5M·2.1M), 동일 배치 평가의 DAgger 학생과 6단계 PPO. 설정과 학습 기록 포함 | `runs/laser/confirm/`, `long2/`, `l6_ppo48_finetune*/`, `retrained_campaign/` |
| [models_all_experiments.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/models_all_experiments.zip) | 나머지 실험 모델: 기본 비교(시드 0~4), 하이퍼파라미터 탐색, BC·DAgger 학생, 단계별 PPO 교사, 초기 실험 X1~X7·X11~X13 | `runs/laser/` |
| [results_raw.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/results_raw.zip) | 표와 그래프의 원시 평가 JSON·CSV | `runs/results/laser/` |
| [LaserMission_windows.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/LaserMission_windows.zip) | 학습·평가에 사용한 Windows 실행 파일 | `runs/laser_refactor_release/` |
| [LaserMission_play_windows.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/LaserMission_play_windows.zip) | 같은 게임 규칙의 직접 플레이용 실행 파일 | `runs/laser_game_release/` |
| [LaserMission_windows_paired_eval.zip](https://github.com/changxeokSong/reinforcement_learning/releases/download/v1.0/LaserMission_windows_paired_eval.zip) | 부록의 동일 배치 비교용 실행 파일 | `runs/laser_paired_release/` |

~~~python
from algos.common import load_policy
policy = load_policy("runs/laser/long2/ppo_tuned_48m_seed3/model.pt", greedy=True)
~~~

체크포인트 안의 학습 설정에 남은 로컬 경로는 저장소 기준 상대 경로로 바꿨다. 가중치는 학습 결과 그대로다.

## 코드 구성

| 경로 | 내용 |
| --- | --- |
| `algos/` | PPO·Double DQN·이산 SAC 구현 |
| `laser/` | Unity 환경 연결(`env.py`), 학습(`train.py`), 실험 실행(`experiments.py`), 평가·관전·모방학습·충돌 예측 평가 |
| `unity/LaserMission/` | Unity 6000.0.85f2 프로젝트. 게임 규칙, 관측, 보상, 빌드 스크립트 |
| `tests/` | 알고리즘(CartPole)과 환경 보상·종료 조건, 빌드 간 회귀 검사 |
| `docs/` | 환경 설계, 실험 결과, 그림 |

Unity에서 실행 파일을 직접 빌드하려면 Unity Hub에서 **Unity 6000.0.85f2**와 Windows Build Support를 설치한 뒤 실행한다.

~~~powershell
& "C:\Program Files\Unity\Hub\Editor\6000.0.85f2\Editor\Unity.exe" -batchmode -quit -projectPath (Resolve-Path unity/LaserMission).Path -executeMethod LaserBuild.All
~~~

빌드 후 `.venv-unity\Scripts\python -m tests.check_laser`로 보상·종료 플래그를 검사한다. 알고리즘 구현은 `requirements.txt` 환경에서 `python -m tests.check_algos`로 CartPole 학습을 확인한다.

## 참고 자료

- Schulman et al. (2017). Proximal Policy Optimization Algorithms. arXiv:1707.06347.
- van Hasselt et al. (2016). Deep Reinforcement Learning with Double Q-learning. AAAI.
- Christodoulou (2019). Soft Actor-Critic for Discrete Action Settings. arXiv:1910.07207.
- Ross et al. (2011). A Reduction of Imitation Learning and Structured Prediction to No-Regret Online Learning. AISTATS.

알고리즘은 위 논문을 참고해 PyTorch로 구현했다. Unity ML-Agents는 Unity와 Python 사이의 통신에만 사용했다. 코드와 문서 작성에 AI 코딩 도구(Claude Code, Codex)를 활용했으며, 작성된 코드와 실험 결과는 팀원들이 검토하고 확인했다.
