import requests
import time

API_URL = "http://localhost:8000/api"

def run_tests():
    try:
        # Wait for server to be up
        for _ in range(5):
            try:
                requests.get("http://localhost:8000/docs", timeout=2)
                break
            except:
                time.sleep(1)

        # 1. Register
        print("Testing Registration...")
        res = requests.post(f"{API_URL}/auth/register", json={
            "name": "Test User",
            "email": "test@example.com",
            "password": "password123"
        })
        if res.status_code == 400 and "already registered" in res.text:
            print("User already registered. Proceeding...")
        else:
            assert res.status_code == 200, f"Register failed: {res.text}"

        # 2. Login
        print("Testing Login...")
        res = requests.post(f"{API_URL}/auth/login", data={
            "username": "test@example.com",
            "password": "password123"
        })
        assert res.status_code == 200, f"Login failed: {res.text}"
        token = res.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 3. Start Interview
        print("Starting Interview...")
        res = requests.post(f"{API_URL}/interview/start", json={
            "job_role": "Software Engineer",
            "experience_level": "mid",
            "interview_type": "text"
        }, headers=headers)
        assert res.status_code == 200, f"Start failed: {res.text}"
        interview_id = res.json()["id"]

        # 4. Generate Question
        print(f"Generating question for interview {interview_id}...")
        res = requests.post(f"{API_URL}/interview/{interview_id}/generate-question", headers=headers)
        assert res.status_code == 200, f"Generate failed: {res.text}"
        q = res.json()
        q_id = q["id"]

        # 5. Answer Question
        print(f"Answering question {q_id}...")
        res = requests.post(f"{API_URL}/interview/{interview_id}/answer/{q_id}", data={
            "answer_text": "I am great at coding."
        }, headers=headers)
        assert res.status_code == 200, f"Answer failed: {res.text}"

        # 6. End Interview
        print("Ending interview...")
        res = requests.post(f"{API_URL}/interview/{interview_id}/end", headers=headers)
        assert res.status_code == 200, f"End failed: {res.text}"

        # 7. Get History
        print("Fetching history...")
        res = requests.get(f"{API_URL}/interview/history", headers=headers)
        assert res.status_code == 200, f"History failed: {res.text}"
        
        print("ALL TESTS PASSED SUCCESSFULLY!")
    except Exception as e:
        print(f"ERROR: {e}")

if __name__ == "__main__":
    run_tests()
