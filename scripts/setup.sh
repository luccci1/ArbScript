#!/bin/bash

# Sports Arbitrage Platform Setup Script
# This script sets up the complete development environment

set -e

echo "🚀 Setting up Sports Arbitrage Platform..."

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

# Check if Docker Compose is installed
if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

# Create environment file if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp config.env.example .env
    echo "⚠️  Please edit .env file with your API keys and configuration."
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p monitoring/grafana/dashboards
mkdir -p monitoring/grafana/datasources
mkdir -p logs
mkdir -p data/postgres
mkdir -p data/redis

# Set up database initialization script
echo "🗄️  Setting up database initialization..."
cat > scripts/init-db.sql << EOF
-- Create database and user
CREATE DATABASE arbitrage_db;
CREATE USER arbitrage_user WITH PASSWORD 'arbitrage_password';
GRANT ALL PRIVILEGES ON DATABASE arbitrage_db TO arbitrage_user;

-- Connect to the database
\c arbitrage_db;

-- Grant schema privileges
GRANT ALL ON SCHEMA public TO arbitrage_user;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO arbitrage_user;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO arbitrage_user;
EOF

# Set up Grafana datasource
echo "📊 Setting up Grafana datasource..."
cat > monitoring/grafana/datasources/prometheus.yml << EOF
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: true
EOF

# Set up Grafana dashboard
echo "📈 Setting up Grafana dashboard..."
cat > monitoring/grafana/dashboards/arbitrage.json << EOF
{
  "dashboard": {
    "id": null,
    "title": "Arbitrage Platform",
    "tags": ["arbitrage"],
    "style": "dark",
    "timezone": "browser",
    "panels": [
      {
        "id": 1,
        "title": "Quotes Ingested Per Minute",
        "type": "stat",
        "targets": [
          {
            "expr": "rate(quotes_ingested_total[1m]) * 60",
            "legendFormat": "Quotes/min"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 0}
      },
      {
        "id": 2,
        "title": "Stale Quote Rate",
        "type": "stat",
        "targets": [
          {
            "expr": "rate(stale_quotes_total[5m]) / rate(quotes_total[5m])",
            "legendFormat": "Stale Rate"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 0}
      },
      {
        "id": 3,
        "title": "Plans Emitted",
        "type": "stat",
        "targets": [
          {
            "expr": "rate(planner_plans_emitted_total[1m]) * 60",
            "legendFormat": "Plans/min"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 8}
      },
      {
        "id": 4,
        "title": "Average Edge",
        "type": "stat",
        "targets": [
          {
            "expr": "avg(planner_edge_after_pct)",
            "legendFormat": "Avg Edge %"
          }
        ],
        "gridPos": {"h": 8, "w": 12, "x": 12, "y": 8}
      }
    ],
    "time": {
      "from": "now-1h",
      "to": "now"
    },
    "refresh": "5s"
  }
}
EOF

# Set up Grafana dashboard provisioning
cat > monitoring/grafana/dashboards/dashboard.yml << EOF
apiVersion: 1

providers:
  - name: 'arbitrage'
    orgId: 1
    folder: ''
    type: file
    disableDeletion: false
    updateIntervalSeconds: 10
    allowUiUpdates: true
    options:
      path: /etc/grafana/provisioning/dashboards
EOF

# Build Docker images
echo "🐳 Building Docker images..."
docker-compose build

# Start services
echo "🚀 Starting services..."
docker-compose up -d postgres redis

# Wait for database to be ready
echo "⏳ Waiting for database to be ready..."
sleep 10

# Run database migrations
echo "🗄️  Running database migrations..."
docker-compose run --rm api-gateway alembic upgrade head

# Start all services
echo "🚀 Starting all services..."
docker-compose up -d

echo "✅ Setup complete!"
echo ""
echo "🌐 Services available at:"
echo "  - API Gateway: http://localhost:8000"
echo "  - Admin UI: http://localhost:3000"
echo "  - Grafana: http://localhost:3001 (admin/admin)"
echo "  - Prometheus: http://localhost:9090"
echo ""
echo "📚 Next steps:"
echo "  1. Edit .env file with your API keys"
echo "  2. Restart services: docker-compose restart"
echo "  3. Check logs: docker-compose logs -f"
echo "  4. Run tests: docker-compose exec api-gateway python -m pytest"
echo ""
echo "🔧 Useful commands:"
echo "  - View logs: docker-compose logs -f [service]"
echo "  - Stop services: docker-compose down"
echo "  - Restart services: docker-compose restart"
echo "  - Scale services: docker-compose up -d --scale [service]=N"


