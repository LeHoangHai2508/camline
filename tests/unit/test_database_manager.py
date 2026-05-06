"""
Unit tests cho DatabaseManager

Test các chức năng cơ bản:
- Database initialization
- Schema creation
- CRUD operations
- Thread safety
- Performance optimization
"""

import pytest
import sqlite3
import threading
import time
import tempfile
import os
from pathlib import Path

# Import DatabaseManager
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from src.data_layer.database_manager import DatabaseManager


@pytest.fixture
def temp_db():
    """Tạo temporary database cho testing"""
    # Tạo temporary file
    fd, path = tempfile.mkstemp(suffix='.db')
    os.close(fd)
    
    # Tạo DatabaseManager với temp database
    db = DatabaseManager(path)
    
    yield db
    
    # Cleanup
    try:
        os.unlink(path)
    except:
        pass


def test_database_initialization(temp_db):
    """Test database được khởi tạo đúng với schema"""
    # Kiểm tra các tables đã được tạo
    with temp_db.get_connection() as conn:
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )
        tables = [row[0] for row in cursor.fetchall()]
    
    assert 'templates' in tables
    assert 'scan_logs' in tables
    assert 'system_metadata' in tables
    assert 'performance_metrics' in tables
    print("✅ Database schema initialized correctly")


def test_wal_mode_enabled(temp_db):
    """Test WAL mode đã được enable"""
    with temp_db.get_connection() as conn:
        cursor = conn.execute("PRAGMA journal_mode")
        mode = cursor.fetchone()[0]
    
    assert mode.upper() == 'WAL'
    print(f"✅ WAL mode enabled: {mode}")


def test_insert_template(temp_db):
    """Test insert template vào database"""
    query = """
        INSERT INTO templates (
            template_name, upper_image_path, lower_image_path,
            upper_expected_text, lower_expected_text
        ) VALUES (?, ?, ?, ?, ?)
    """
    
    params = (
        "Test Template",
        "templates/upper/test.jpg",
        "templates/lower/test.jpg",
        "HELLO WORLD",
        "TEST 12345"
    )
    
    template_id = temp_db.execute_insert(query, params)
    
    assert template_id > 0
    print(f"✅ Template inserted with ID: {template_id}")
    
    # Verify template was inserted
    result = temp_db.execute_query(
        "SELECT * FROM templates WHERE template_id = ?",
        (template_id,),
        fetch_one=True
    )
    
    assert result is not None
    assert result['template_name'] == "Test Template"
    print("✅ Template retrieved successfully")


def test_insert_scan_log(temp_db):
    """Test insert scan log"""
    # First insert a template
    template_id = temp_db.execute_insert(
        """INSERT INTO templates (template_name, upper_image_path, lower_image_path)
           VALUES (?, ?, ?)""",
        ("Test Template Scan", "upper.jpg", "lower.jpg")
    )
    
    # Insert scan log
    query = """
        INSERT INTO scan_logs (
            template_id, upper_ocr_text, upper_text_similarity,
            upper_ocr_ok, upper_pattern_score, upper_pattern_ok,
            upper_overall_ok, lower_ocr_text, lower_text_similarity,
            lower_ocr_ok, lower_pattern_score, lower_pattern_ok,
            lower_overall_ok, final_result, processing_time
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    
    params = (
        template_id, "HELLO", 0.95, True, 0.92, True, True,
        "WORLD", 0.88, True, 0.90, True, True, "OK", 0.785
    )
    
    scan_id = temp_db.execute_insert(query, params)
    
    assert scan_id > 0
    print(f"✅ Scan log inserted with ID: {scan_id}")


def test_query_with_filter(temp_db):
    """Test query với filtering"""
    # Insert test data
    template_id = temp_db.execute_insert(
        """INSERT INTO templates (template_name, upper_image_path, lower_image_path)
           VALUES (?, ?, ?)""",
        ("Test Template Filter", "upper.jpg", "lower.jpg")
    )
    
    # Insert multiple scan logs
    for i in range(5):
        result = "OK" if i % 2 == 0 else "NG"
        temp_db.execute_insert(
            """INSERT INTO scan_logs (template_id, final_result, processing_time)
               VALUES (?, ?, ?)""",
            (template_id, result, 0.8 + i * 0.01)
        )
    
    # Query OK results
    ok_results = temp_db.execute_query(
        "SELECT * FROM scan_logs WHERE final_result = ?",
        ("OK",)
    )
    
    assert len(ok_results) == 3
    print(f"✅ Query filtering works: {len(ok_results)} OK results")


def test_concurrent_access(temp_db):
    """Test thread-safe concurrent access"""
    # Insert a template first
    template_id = temp_db.execute_insert(
        """INSERT INTO templates (template_name, upper_image_path, lower_image_path)
           VALUES (?, ?, ?)""",
        ("Test Template Concurrent", "upper.jpg", "lower.jpg")
    )
    
    results = []
    errors = []
    
    def insert_scan_log(thread_id):
        """Insert scan log từ thread"""
        try:
            scan_id = temp_db.execute_insert(
                """INSERT INTO scan_logs (template_id, final_result, processing_time)
                   VALUES (?, ?, ?)""",
                (template_id, "OK", 0.8)
            )
            results.append(scan_id)
        except Exception as e:
            errors.append(e)
    
    # Tạo 10 threads insert đồng thời
    threads = []
    for i in range(10):
        t = threading.Thread(target=insert_scan_log, args=(i,))
        threads.append(t)
        t.start()
    
    # Wait for all threads
    for t in threads:
        t.join()
    
    # Verify
    assert len(errors) == 0, f"Errors occurred: {errors}"
    assert len(results) == 10
    print(f"✅ Concurrent access works: {len(results)} inserts from 10 threads")


def test_batch_insert_performance(temp_db):
    """Test batch insert performance"""
    # Insert a template
    template_id = temp_db.execute_insert(
        """INSERT INTO templates (template_name, upper_image_path, lower_image_path)
           VALUES (?, ?, ?)""",
        ("Test Template Batch", "upper.jpg", "lower.jpg")
    )
    
    # Prepare batch data
    batch_data = [
        (template_id, "OK", 0.8 + i * 0.001)
        for i in range(100)
    ]
    
    # Measure batch insert time
    start = time.time()
    count = temp_db.execute_batch_insert(
        """INSERT INTO scan_logs (template_id, final_result, processing_time)
           VALUES (?, ?, ?)""",
        batch_data
    )
    elapsed = time.time() - start
    
    assert count == 100
    print(f"✅ Batch insert: {count} rows in {elapsed*1000:.2f}ms")
    print(f"   Average: {elapsed*1000/count:.2f}ms per row")


def test_database_stats(temp_db):
    """Test get database statistics"""
    stats = temp_db.get_database_stats()
    
    assert 'templates_count' in stats
    assert 'scan_logs_count' in stats
    assert 'database_size_mb' in stats
    assert 'journal_mode' in stats
    
    print("✅ Database stats:")
    for key, value in stats.items():
        print(f"   {key}: {value}")


def test_insert_performance(temp_db):
    """Test single insert performance < 50ms"""
    # Insert a template
    template_id = temp_db.execute_insert(
        """INSERT INTO templates (template_name, upper_image_path, lower_image_path)
           VALUES (?, ?, ?)""",
        ("Test Template Perf", "upper.jpg", "lower.jpg")
    )
    
    # Measure insert time
    times = []
    for i in range(10):
        start = time.time()
        temp_db.execute_insert(
            """INSERT INTO scan_logs (template_id, final_result, processing_time)
               VALUES (?, ?, ?)""",
            (template_id, "OK", 0.8)
        )
        elapsed = time.time() - start
        times.append(elapsed * 1000)  # Convert to ms
    
    avg_time = sum(times) / len(times)
    max_time = max(times)
    
    print(f"✅ Insert performance:")
    print(f"   Average: {avg_time:.2f}ms")
    print(f"   Max: {max_time:.2f}ms")
    
    assert max_time < 50, f"Insert time {max_time}ms exceeded 50ms target"


if __name__ == "__main__":
    """Run tests manually"""
    print("=" * 60)
    print("Running Database Manager Tests")
    print("=" * 60)
    
    # Helper function to create fresh database for each test
    def run_test(test_func, test_name):
        fd, path = tempfile.mkstemp(suffix='.db')
        os.close(fd)
        db = DatabaseManager(path)
        try:
            print(f"\n{test_name}...")
            test_func(db)
        finally:
            try:
                os.unlink(path)
            except:
                pass
    
    try:
        run_test(test_database_initialization, "1. Testing database initialization")
        run_test(test_wal_mode_enabled, "2. Testing WAL mode")
        run_test(test_insert_template, "3. Testing insert template")
        run_test(test_insert_scan_log, "4. Testing insert scan log")
        run_test(test_query_with_filter, "5. Testing query with filter")
        run_test(test_concurrent_access, "6. Testing concurrent access")
        run_test(test_batch_insert_performance, "7. Testing batch insert performance")
        run_test(test_database_stats, "8. Testing database stats")
        run_test(test_insert_performance, "9. Testing insert performance")
        
        print("\n" + "=" * 60)
        print("✅ All tests passed!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
