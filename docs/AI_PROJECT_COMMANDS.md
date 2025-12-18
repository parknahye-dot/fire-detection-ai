# AI_PROJECT_COMMANDS.md

본 문서는 **정상 동작이 확인된 명령어만** 누적 기록한다.
실패, 시도, 우회, 임시 테스트는 포함하지 않는다.

---

## 1. WSL 초기화 및 Ubuntu 재설치

```bash
wsl --shutdown
wsl --unregister Ubuntu-24.04
wsl --install -d Ubuntu-24.04
```

---

## 2. Docker Engine 설치 (WSL 내부)

```bash
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
wsl --shutdown
```

---

## 3. 프로젝트 디렉토리 생성

```bash
mkdir -p ~/Projects/fire-project
cd ~/Projects/fire-project
mkdir -p backend docs
```

---

## 4. Backend 가상환경 및 FastAPI 설치

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install fastapi "uvicorn[standard]"
pip freeze > requirements.txt
```

---

## 5. FastAPI 최소 동작 확인

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
curl http://localhost:8000/health
```

---

## 6. Backend Docker 이미지 빌드

```bash
docker build -t fire-backend:dev .
docker run --rm -p 8000:8000 fire-backend:dev
```

---

## 7. Docker Compose (Backend only)

```bash
docker compose up --build
curl http://localhost:8000/health
docker compose down
```

---

## 8. Docker Compose (Backend + DB)

```bash
docker compose up -d --build
docker compose ps
```

---

## 9. DB 최소 검증

```bash
docker compose exec -T db mysql -uroot -proot -e "SELECT 1; SHOW DATABASES;"
docker compose exec -T db mysql -uroot -proot fire_db -e "SELECT DATABASE(); SHOW TABLES;"
```

---

## 10. Backend ↔ DB 연결 검증

```bash
curl http://localhost:8000/health/db
docker compose exec backend python -c "from app.db import ping_db; ping_db()"
```

---

※ 본 문서는 재현을 위한 기록이며, 설명 목적이 아니다.
