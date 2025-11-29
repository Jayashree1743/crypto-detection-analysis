-- Database initialization script for Crypto Manipulation Detection System

-- Create database schema
CREATE TABLE IF NOT EXISTS manipulation_alerts (
    id SERIAL PRIMARY KEY,
    exchange VARCHAR(50) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    manipulation_type VARCHAR(50) NOT NULL,
    confidence_score DECIMAL(5,4) NOT NULL,
    risk_level VARCHAR(20) NOT NULL,
    description TEXT,
    features JSONB,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    acknowledged_at TIMESTAMP WITH TIME ZONE,
    resolved_at TIMESTAMP WITH TIME ZONE,
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'acknowledged', 'resolved', 'false_positive'))
);

-- Index for efficient querying
CREATE INDEX IF NOT EXISTS idx_alerts_timestamp ON manipulation_alerts(timestamp);
CREATE INDEX IF NOT EXISTS idx_alerts_exchange_symbol ON manipulation_alerts(exchange, symbol);
CREATE INDEX IF NOT EXISTS idx_alerts_manipulation_type ON manipulation_alerts(manipulation_type);
CREATE INDEX IF NOT EXISTS idx_alerts_risk_level ON manipulation_alerts(risk_level);
CREATE INDEX IF NOT EXISTS idx_alerts_status ON manipulation_alerts(status);

-- Model registry table
CREATE TABLE IF NOT EXISTS model_registry (
    id SERIAL PRIMARY KEY,
    model_name VARCHAR(100) NOT NULL UNIQUE,
    version VARCHAR(50) NOT NULL,
    model_type VARCHAR(50) NOT NULL,
    algorithm VARCHAR(100) NOT NULL,
    training_data_size INTEGER,
    features_used TEXT[],
    hyperparameters JSONB,
    performance_metrics JSONB,
    is_production BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    deployed_at TIMESTAMP WITH TIME ZONE,
    training_completed_at TIMESTAMP WITH TIME ZONE
);

-- Experiment tracking table (for MLflow integration)
CREATE TABLE IF NOT EXISTS mlflow_experiments (
    experiment_id VARCHAR(100) PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    artifact_location TEXT,
    lifecycle_stage VARCHAR(20) DEFAULT 'active',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Model artifacts table
CREATE TABLE IF NOT EXISTS model_artifacts (
    id SERIAL PRIMARY KEY,
    model_registry_id INTEGER REFERENCES model_registry(id),
    artifact_path TEXT NOT NULL,
    artifact_type VARCHAR(50) NOT NULL,
    file_size BIGINT,
    checksum VARCHAR(100),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- System metrics table
CREATE TABLE IF NOT EXISTS system_metrics (
    id SERIAL PRIMARY KEY,
    metric_name VARCHAR(100) NOT NULL,
    metric_value DECIMAL(15,6),
    metric_tags JSONB,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Data quality checks table
CREATE TABLE IF NOT EXISTS data_quality_checks (
    id SERIAL PRIMARY KEY,
    check_name VARCHAR(100) NOT NULL,
    table_name VARCHAR(100),
    column_name VARCHAR(100),
    check_result VARCHAR(20) NOT NULL CHECK (check_result IN ('PASS', 'FAIL', 'WARN')),
    expected_value TEXT,
    actual_value TEXT,
    threshold_value DECIMAL(15,6),
    details JSONB,
    timestamp TIMESTAMP WITH TIME ZONE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Feature store table
CREATE TABLE IF NOT EXISTS feature_store (
    id SERIAL PRIMARY KEY,
    exchange VARCHAR(50) NOT NULL,
    symbol VARCHAR(20) NOT NULL,
    feature_window_start TIMESTAMP WITH TIME ZONE NOT NULL,
    feature_window_end TIMESTAMP WITH TIME ZONE NOT NULL,
    features JSONB NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(exchange, symbol, feature_window_start, feature_window_end)
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_feature_store_exchange_symbol ON feature_store(exchange, symbol);
CREATE INDEX IF NOT EXISTS idx_feature_store_timestamp ON feature_store(feature_window_start);

-- Create materialized views for common queries

-- Active alerts summary
CREATE MATERIALIZED VIEW IF NOT EXISTS active_alerts_summary AS
SELECT 
    manipulation_type,
    COUNT(*) as alert_count,
    AVG(confidence_score) as avg_confidence,
    MAX(timestamp) as latest_alert
FROM manipulation_alerts 
WHERE status = 'active'
GROUP BY manipulation_type;

-- Risk level distribution
CREATE MATERIALIZED VIEW IF NOT EXISTS risk_level_distribution AS
SELECT 
    risk_level,
    COUNT(*) as alert_count,
    manipulation_type
FROM manipulation_alerts 
WHERE status = 'active'
GROUP BY risk_level, manipulation_type;

-- Create functions for data maintenance

-- Function to clean old alerts
CREATE OR REPLACE FUNCTION cleanup_old_alerts(retention_days INTEGER DEFAULT 30)
RETURNS INTEGER AS $$
DECLARE
    deleted_count INTEGER;
BEGIN
    -- Archive old resolved alerts
    UPDATE manipulation_alerts 
    SET status = 'archived' 
    WHERE status IN ('resolved', 'false_positive') 
    AND created_at < CURRENT_TIMESTAMP - INTERVAL '1 day' * retention_days;
    
    GET DIAGNOSTICS deleted_count = ROW_COUNT;
    
    -- Refresh materialized views
    REFRESH MATERIALIZED VIEW CONCURRENTLY active_alerts_summary;
    REFRESH MATERIALIZED VIEW CONCURRENTLY risk_level_distribution;
    
    RETURN deleted_count;
END;
$$ LANGUAGE plpgsql;

-- Function to get model performance over time
CREATE OR REPLACE FUNCTION get_model_performance_trend(
    model_name VARCHAR,
    days_back INTEGER DEFAULT 30
)
RETURNS TABLE (
    date DATE,
    avg_confidence DECIMAL,
    alert_count BIGINT
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        DATE(timestamp) as date,
        AVG(confidence_score) as avg_confidence,
        COUNT(*) as alert_count
    FROM manipulation_alerts 
    WHERE manipulation_type = model_name
    AND timestamp >= CURRENT_TIMESTAMP - INTERVAL '1 day' * days_back
    GROUP BY DATE(timestamp)
    ORDER BY date;
END;
$$ LANGUAGE plpgsql;

-- Insert default model registry entries
INSERT INTO model_registry (model_name, version, model_type, algorithm) VALUES
('wash_trading_detector', '1.0.0', 'anomaly_detection', 'IsolationForest'),
('pump_dump_detector', '1.0.0', 'classification', 'XGBoost'),
('fake_volume_detector', '1.0.0', 'classification', 'RandomForest')
ON CONFLICT (model_name) DO NOTHING;

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO postgres;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO postgres;

-- Enable Row Level Security (optional)
-- ALTER TABLE manipulation_alerts ENABLE ROW LEVEL SECURITY;

-- Create policies for row level security (if needed)
-- CREATE POLICY manipulation_alerts_policy ON manipulation_alerts
-- FOR ALL TO authenticated_users
-- USING (true);
