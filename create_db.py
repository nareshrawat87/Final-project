import pymysql
try:
    conn = pymysql.connect(host='localhost', user='root', password='password')
    conn.cursor().execute('CREATE DATABASE IF NOT EXISTS ai_interview_db')
    conn.close()
    print('Database created or already exists')
except Exception as e:
    print(f'Error: {e}')
