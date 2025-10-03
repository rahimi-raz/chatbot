# 🤖 Chatbot Project

## 🚀 Getting Started

###  Prerequisites

- [Docker](https://www.docker.com/get-started)
- [Docker Compose](https://docs.docker.com/compose/)



### Project Structure

```bash
chatbot-backend/
.
├── chatbot.env
├── config
├── docker
│   ├── docker-compose-local.yml
│   ├── Dockerfile
│   └── requirements.txt
├── load_data.log
├── logs
├── models

├── README.md
├── runserver.py
├── script
│   └── load_hash_data_to_redis.py
├── src
│   ├── api
│   ├── core
│   │   └── db
│   │       ├── oracle
│   │       │  
│   │       │   ├── query.py
│   │       │   └── schema.py
│   │       └── redis.py
│   └── logger.py
```

##  🛠️ Setup & Run
### 1. Clone the repo



```bash
git clone https://github.com/yourusername/chatbot-project.git
cd chatbot-project
```
### 2. Configure environment variables
Create a chatbot.env file at the root with following values:


DB_DSN=****
DB_USERNAME=****
DB_PASSWORD=****
AB_CHB=****
REPLICATE_API_TOKEN=****

### 3. Run the application


docker compose -f docker/docker-compose-local.yml up --build


The backend should now be running on http://localhost:8000.






## ✅ TODO

- [ ] WebSocket support
- [ ] Unit and integration tests
