# InternTrack: Secure DevOps

Our Secure Software Development Flask app with a Git history, a protected repository,
a test pipeline, a container and a Kubernetes deployment. All data is invented.

Made by: Ravyar Ziad and Danyar Abdulbast

## Run the app and tests on your computer

1. Create a virtual environment (Python 3.10 or newer):
   - Windows: `python -m venv venv` then `venv\Scripts\activate`
     (if PowerShell says running scripts is disabled, first run
     `Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned`)
   - macOS or Linux: `python3 -m venv venv` then `source venv/bin/activate`
2. Install: `pip install -r requirements.txt`
3. Create `.env` with two new keys:
   - Windows PowerShell: `python make_keys.py | Out-File -Encoding ascii .env`
   - macOS or Linux: `python make_keys.py > .env`
4. Test: `python -m pytest -v`
5. Create the test accounts: `python seed.py`
6. Start: `python app.py`, then open http://127.0.0.1:5000

Test account: username `bob`, password `Internship-2026`.

## Pipeline

`.github/workflows/ci.yml` runs pytest on every push and pull request.
It needs a repository secret named `SECRET_KEY`.

## Docker

    docker build -t myapp:v1 .
    docker run -p 5000:5000 --env-file .env myapp:v1
    docker run --rm myapp:v1 ls -a

Open http://127.0.0.1:5000. The container starts with an empty database, so register an account.
On a Mac, if port 5000 is busy, turn off AirPlay Receiver in System Settings.

## Kubernetes

    minikube image load myapp:v1        # only if you use minikube
    kubectl create secret generic interntrack-secrets --from-env-file=.env
    kubectl apply -f k8s/
    kubectl get pods
    kubectl port-forward service/interntrack 8080:80

Open http://127.0.0.1:8080.

## DevOps files

| File | What it does |
|---|---|
| `.gitignore` | Keeps venv, .env and databases out of Git |
| `.env.example` | Shows which keys are needed, without real values |
| `.github/workflows/ci.yml` | Test pipeline |
| `Dockerfile`, `.dockerignore` | Build the image without .env, .git or venv |
| `k8s/deployment.yaml` | 2 replicas of `myapp:v1` |
| `k8s/service.yaml` | One address for both Pods |
