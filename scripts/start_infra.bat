@echo off
echo Starting infrastructure services...
docker-compose up -d
echo.
echo Waiting for services to be healthy...
timeout /t 15 /nobreak >nul
echo.
echo Services started:
echo   Neo4j Browser: http://localhost:7474
echo   Qdrant UI:     http://localhost:6333/dashboard
echo   PostgreSQL:    localhost:5432
