"""
Database Schema Definition for Cam AI Dual-Camera Label Inspection System

Định nghĩa schema cho SQLite database bao gồm:
- templates: Lưu trữ template configurations
- scan_logs: Lưu trữ kết quả inspection
- system_metadata: Lưu trữ system configuration
- performance_metrics: Lưu trữ aggregated statistics
"""

# SQL Schema cho tất cả các bảng
SCHEMA_SQL = """
-- Templates table
CREATE TABLE IF NOT EXISTS templates (
    template_id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_name TEXT NOT NULL UNIQUE,
    upper_image_path TEXT NOT NULL,
    lower_image_path TEXT NOT NULL,
    upper_expected_text TEXT,
    lower_expected_text TEXT,
    upper_ocr_roi TEXT,  -- JSON: {"x": 0, "y": 0, "width": 100, "height": 100}
    lower_ocr_roi TEXT,  -- JSON
    text_threshold REAL DEFAULT 0.85,
    match_threshold REAL DEFAULT 0.85,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    active BOOLEAN DEFAULT 1
);

-- Indexes cho templates table
CREATE INDEX IF NOT EXISTS idx_templates_name ON templates(template_name);
CREATE INDEX IF NOT EXISTS idx_templates_active ON templates(active);

-- Scan logs table
CREATE TABLE IF NOT EXISTS scan_logs (
    scan_id INTEGER PRIMARY KEY AUTOINCREMENT,
    template_id INTEGER NOT NULL,
    scan_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Upper camera results
    upper_ocr_text TEXT,
    upper_text_similarity REAL,
    upper_ocr_ok BOOLEAN,
    upper_pattern_score REAL,
    upper_pattern_ok BOOLEAN,
    upper_overall_ok BOOLEAN,
    
    -- Lower camera results
    lower_ocr_text TEXT,
    lower_text_similarity REAL,
    lower_ocr_ok BOOLEAN,
    lower_pattern_score REAL,
    lower_pattern_ok BOOLEAN,
    lower_overall_ok BOOLEAN,
    
    -- Final result
    final_result TEXT CHECK(final_result IN ('OK', 'NG')),
    failure_reasons TEXT,  -- JSON array
    
    -- Performance metrics
    processing_time REAL,
    upper_capture_time REAL,
    lower_capture_time REAL,
    upper_ocr_time REAL,
    lower_ocr_time REAL,
    upper_pattern_time REAL,
    lower_pattern_time REAL,
    
    FOREIGN KEY (template_id) REFERENCES templates(template_id)
);

-- Indexes cho scan_logs table
CREATE INDEX IF NOT EXISTS idx_scan_logs_timestamp ON scan_logs(scan_timestamp);
CREATE INDEX IF NOT EXISTS idx_scan_logs_template ON scan_logs(template_id);
CREATE INDEX IF NOT EXISTS idx_scan_logs_result ON scan_logs(final_result);

-- System metadata table
CREATE TABLE IF NOT EXISTS system_metadata (
    key TEXT PRIMARY KEY,
    value TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Performance metrics table (aggregated statistics)
CREATE TABLE IF NOT EXISTS performance_metrics (
    metric_id INTEGER PRIMARY KEY AUTOINCREMENT,
    metric_date DATE DEFAULT (date('now')),
    total_scans INTEGER DEFAULT 0,
    ok_count INTEGER DEFAULT 0,
    ng_count INTEGER DEFAULT 0,
    avg_processing_time REAL,
    min_processing_time REAL,
    max_processing_time REAL,
    avg_ocr_time REAL,
    avg_pattern_time REAL
);

-- Unique index cho performance_metrics
CREATE UNIQUE INDEX IF NOT EXISTS idx_performance_date ON performance_metrics(metric_date);
"""

# Optimization PRAGMAs
OPTIMIZATION_PRAGMAS = """
-- Enable WAL mode for better concurrent access
PRAGMA journal_mode=WAL;

-- Set synchronous mode to NORMAL (balance between safety and performance)
PRAGMA synchronous=NORMAL;

-- Enable memory-mapped I/O (256MB)
PRAGMA mmap_size=268435456;

-- Store temp tables in memory
PRAGMA temp_store=MEMORY;

-- Set cache size to 64MB
PRAGMA cache_size=-64000;

-- Enable foreign keys
PRAGMA foreign_keys=ON;
"""


def get_schema_sql() -> str:
    """
    Trả về SQL schema string
    
    Returns:
        str: SQL schema để tạo tất cả tables và indexes
    """
    return SCHEMA_SQL


def get_optimization_pragmas() -> str:
    """
    Trả về optimization PRAGMA statements
    
    Returns:
        str: PRAGMA statements để tối ưu database performance
    """
    return OPTIMIZATION_PRAGMAS
