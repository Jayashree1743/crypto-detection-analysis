#!/bin/bash

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
PROJECT_NAME="crypto-manipulation-detector"
DEFAULT_ENV="development"

print_header() {
    echo -e "${BLUE}"
    echo "=================================================="
    echo "  Crypto Manipulation Detection System"
    echo "  Quick Start Deployment"
    echo "=================================================="
    echo -e "${NC}"
}

print_step() {
    echo -e "${YELLOW}[STEP]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

check_requirements() {
    print_step "Checking system requirements..."
    
    # Check Docker
    if ! command -v docker &> /dev/null; then
        print_error "Docker is not installed. Please install Docker first."
        exit 1
    fi
    
    # Check Docker Compose
    if ! command -v docker-compose &> /dev/null; then
        print_error "Docker Compose is not installed. Please install Docker Compose first."
        exit 1
    fi
    
    # Check available disk space (minimum 10GB)
    available_space=$(df . | awk 'NR==2 {print $4}')
    if [ $available_space -lt 10485760 ]; then  # 10GB in KB
        print_error "Insufficient disk space. At least 10GB required."
        exit 1
    fi
    
    # Check available memory (minimum 8GB)
    total_memory=$(free -m | awk 'NR==2{printf "%.0f", $2}')
    if [ $total_memory -lt 8192 ]; then
        print_error "Insufficient memory. At least 8GB RAM recommended."
        read -p "Continue anyway? (y/N): " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
    
    print_success "System requirements check passed"
}

setup_environment() {
    print_step "Setting up environment configuration..."
    
    # Create environment file if it doesn't exist
    if [ ! -f ".env" ]; then
        cat > .env << 'EOF'
# Environment Configuration
ENVIRONMENT=development
DEBUG=true

# Kafka Configuration
KAFKA_BOOTSTRAP_SERVERS=kafka:9092

# Redis Configuration
REDIS_HOST=redis
REDIS_PORT=6379

# Database Configuration
DATABASE_HOST=postgres
DATABASE_PORT=5432
DATABASE_NAME=crypto_manipulation
DATABASE_USER=postgres
DATABASE_PASSWORD=postgres

# MLflow Configuration
MLFLOW_TRACKING_URI=http://mlflow:5000
MODEL_REGISTRY_PATH=/app/models

# Monitoring
GRAFANA_URL=http://grafana:3000
LOG_LEVEL=INFO

# Exchange API Keys (Optional)
# BINANCE_API_KEY=your_binance_api_key
# BINANCE_API_SECRET=your_binance_secret
# COINBASE_API_KEY=your_coinbase_key
# COINBASE_API_SECRET=your_coinbase_secret
EOF
        print_success "Created .env file with default configuration"
    else
        print_info ".env file already exists, skipping creation"
    fi
    
    # Create necessary directories
    mkdir -p data/{kafka,redis,postgres,logs}
    mkdir -p models
    mkdir -p notebooks
    mkdir -p tmp/checkpoint
    
    print_success "Environment setup completed"
}

start_services() {
    print_step "Starting services with Docker Compose..."
    
    # Pull latest images
    print_info "Pulling Docker images..."
    docker-compose pull
    
    # Start services in the correct order
    print_info "Starting infrastructure services..."
    docker-compose up -d zookeeper redis postgres
    
    # Wait for database to be ready
    print_info "Waiting for database to be ready..."
    timeout=60
    while ! docker-compose exec -T postgres pg_isready -U postgres > /dev/null 2>&1; do
        sleep 2
        timeout=$((timeout-2))
        if [ $timeout -le 0 ]; then
            print_error "Database startup timeout"
            exit 1
        fi
    done
    
    print_info "Starting application services..."
    docker-compose up -d kafka mlflow spark-master spark-worker
    
    # Wait for MLflow to be ready
    print_info "Waiting for MLflow to be ready..."
    timeout=30
    while ! curl -s http://localhost:5000 > /dev/null; do
        sleep 2
        timeout=$((timeout-2))
        if [ $timeout -le 0 ]; then
            print_error "MLflow startup timeout"
            exit 1
        fi
    done
    
    print_success "Infrastructure services started successfully"
}

train_models() {
    print_step "Training manipulation detection models..."
    
    # Start model training service
    docker-compose --profile training up -d model-training
    
    # Wait for training to complete
    print_info "Waiting for model training to complete..."
    timeout=300  # 5 minutes
    while docker-compose ps model-training | grep -q "Up"; do
        sleep 10
        timeout=$((timeout-10))
        if [ $timeout -le 0 ]; then
            print_error "Model training timeout"
            docker-compose logs model-training
            exit 1
        fi
    done
    
    # Check training results
    if [ -d "models" ] && [ "$(ls -A models)" ]; then
        print_success "Model training completed successfully"
    else
        print_error "Model training failed or no models generated"
        docker-compose logs model-training
        exit 1
    fi
    
    # Stop training service
    docker-compose --profile training down
}

start_application_services() {
    print_step "Starting application services..."
    
    # Start API server and other services
    docker-compose up -d api-server grafana prometheus data-ingestion feature-extraction
    
    # Wait for API server to be ready
    print_info "Waiting for API server to be ready..."
    timeout=60
    while ! curl -s http://localhost:8000/health > /dev/null; do
        sleep 2
        timeout=$((timeout-2))
        if [ $timeout -le 0 ]; then
            print_error "API server startup timeout"
            exit 1
        fi
    done
    
    print_success "Application services started successfully"
}

verify_deployment() {
    print_step "Verifying deployment..."
    
    # Check all services are running
    print_info "Checking service status..."
    failed_services=()
    
    services=("zookeeper" "kafka" "redis" "postgres" "mlflow" "spark-master" "api-server" "grafana")
    
    for service in "${services[@]}"; do
        if ! docker-compose ps $service | grep -q "Up"; then
            failed_services+=($service)
        fi
    done
    
    if [ ${#failed_services[@]} -gt 0 ]; then
        print_error "Some services failed to start: ${failed_services[*]}"
        print_info "Checking logs..."
        for service in "${failed_services[@]}"; do
            echo -e "\n${YELLOW}=== $service logs ===${NC}"
            docker-compose logs --tail=50 $service
        done
        exit 1
    fi
    
    # Test API endpoints
    print_info "Testing API endpoints..."
    
    # Health check
    if curl -s http://localhost:8000/health | grep -q "healthy"; then
        print_success "API health check passed"
    else
        print_error "API health check failed"
        exit 1
    fi
    
    # Model info
    if curl -s http://localhost:8000/models | grep -q "model_name"; then
        print_success "Model endpoint accessible"
    else
        print_error "Model endpoint test failed"
        exit 1
    fi
    
    # Manipulation detection test
    test_data='{
        "exchange": "binance",
        "symbol": "BTCUSDT",
        "volume_1m": 1000.0,
        "volume_5m": 5000.0,
        "volume_30m": 25000.0,
        "volume_ratio_1m": 0.2,
        "price_change_1m": 0.01,
        "price_change_5m": 0.05,
        "price_change_30m": 0.15,
        "volatility_1m": 0.002,
        "volatility_5m": 0.008,
        "spread": 1.5,
        "spread_percentage": 0.001,
        "order_book_imbalance": 0.3,
        "trade_frequency": 150.0,
        "large_trade_count": 5.0,
        "buy_sell_imbalance": 0.2
    }'
    
    if curl -s -X POST http://localhost:8000/predict/manipulation \
         -H "Content-Type: application/json" \
         -d "$test_data" | grep -q "manipulation_type"; then
        print_success "Manipulation detection API test passed"
    else
        print_error "Manipulation detection API test failed"
        exit 1
    fi
    
    print_success "All deployment verification tests passed"
}

display_access_info() {
    echo -e "\n${GREEN}=================================================="
    echo "  Deployment Complete!"
    echo "==================================================${NC}\n"
    
    echo -e "${BLUE}Access Information:${NC}"
    echo -e "  ${YELLOW}Web Dashboard:${NC}    http://localhost:3000"
    echo -e "  ${YELLOW}API Documentation:${NC} http://localhost:8000/docs"
    echo -e "  ${YELLOW}API Health:${NC}      http://localhost:8000/health"
    echo -e "  ${YELLOW}MLflow UI:${NC}       http://localhost:5000"
    echo -e "  ${YELLOW}Grafana:${NC}         http://localhost:3000 (admin/admin)"
    echo -e "  ${YELLOW}Spark UI:${NC}        http://localhost:8080"
    echo -e "  ${YELLOW}Prometheus:${NC}      http://localhost:9090"
    
    echo -e "\n${BLUE}Default Credentials:${NC}"
    echo -e "  ${YELLOW}Grafana:${NC}         admin/admin"
    echo -e "  ${YELLOW}Database:${NC}        postgres/postgres"
    
    echo -e "\n${BLUE}Useful Commands:${NC}"
    echo -e "  ${YELLOW}View logs:${NC}       docker-compose logs -f [service_name]"
    echo -e "  ${YELLOW}Stop services:${NC}   docker-compose down"
    echo -e "  ${YELLOW}Restart service:${NC} docker-compose restart [service_name]"
    echo -e "  ${YELLOW}Check status:${NC}    docker-compose ps"
    
    echo -e "\n${BLUE}Next Steps:${NC}"
    echo -e "  1. Access the web dashboard at http://localhost:3000"
    echo -e "  2. Explore the API documentation at http://localhost:8000/docs"
    echo -e "  3. Check model performance in MLflow at http://localhost:5000"
    echo -e "  4. Monitor system health in Grafana at http://localhost:3000"
    
    echo -e "\n${GREEN}For production deployment, see DEPLOYMENT.md${NC}\n"
}

cleanup_on_error() {
    if [ $? -ne 0 ]; then
        print_error "Deployment failed. Cleaning up..."
        docker-compose down -v 2>/dev/null || true
        exit 1
    fi
}

main() {
    # Set up error handling
    trap cleanup_on_error EXIT
    
    print_header
    
    # Parse command line arguments
    ENV=${1:-$DEFAULT_ENV}
    SKIP_TRAINING=${2:-false}
    
    print_info "Environment: $ENV"
    if [ "$SKIP_TRAINING" = "true" ]; then
        print_info "Model training will be skipped"
    fi
    
    # Run deployment steps
    check_requirements
    setup_environment
    start_services
    
    if [ "$SKIP_TRAINING" != "true" ]; then
        train_models
    fi
    
    start_application_services
    verify_deployment
    
    # Disable error handling for successful completion
    trap - EXIT
    
    display_access_info
    
    print_success "Crypto Manipulation Detection System deployed successfully!"
}

# Handle script arguments
case "$1" in
    --help|-h)
        echo "Usage: $0 [environment] [skip-training]"
        echo ""
        echo "Arguments:"
        echo "  environment    deployment environment (default: development)"
        echo "  skip-training  skip model training (default: false)"
        echo ""
        echo "Examples:"
        echo "  $0                    # Standard development deployment"
        echo "  $0 production         # Production deployment"
        echo "  $0 development true   # Skip model training"
        echo ""
        exit 0
        ;;
    *)
        main "$@"
        ;;
esac