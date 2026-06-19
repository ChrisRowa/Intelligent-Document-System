import time
print("Starting import test...")
start = time.time()
from enhanced_app import app
print(f"Import successful in {time.time() - start:.2f}s")
