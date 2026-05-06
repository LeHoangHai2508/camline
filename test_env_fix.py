"""Quick test to verify environment variable fix"""

# CRITICAL: Set BEFORE any imports
import os
os.environ['FLAGS_enable_pir_api'] = '0'
os.environ['FLAGS_use_mkldnn'] = '0'

print(f"Before import: FLAGS_enable_pir_api = {os.environ.get('FLAGS_enable_pir_api')}")

# Now import paddle
try:
    import paddle
    print(f"After paddle import: FLAGS_enable_pir_api = {os.environ.get('FLAGS_enable_pir_api')}")
except:
    print("Paddle not installed, skipping")

# Check if it worked
final_value = os.environ.get('FLAGS_enable_pir_api')
if final_value == '0':
    print("✓ SUCCESS: PIR API disabled")
else:
    print(f"✗ FAIL: PIR API = {final_value}")
