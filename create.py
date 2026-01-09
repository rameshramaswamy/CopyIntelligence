import os

def update_structure_phase5():
    root_dir = "genie_ai_core"
    
    # New structures for Phase 5
    structure = {
        "src": {
            "observability": ["__init__.py", "tracer.py", "middleware.py"],
            "cache": ["__init__.py", "semantic_cache.py", "redis_backend.py"],
            "governance": ["__init__.py", "throttling.py", "cost_control.py"],
        },
        "tests": {
            "regression": ["__init__.py", "golden_set.json", "runner.py", "evaluator.py"]
        }
    }

    print(f"🛡️ Injecting 'Enterprise Hardening' components into '{root_dir}'...")

    def create_recursive(path, content):
        if not os.path.exists(path):
            os.makedirs(path)
        
        if isinstance(content, dict):
            for name, sub_content in content.items():
                create_recursive(os.path.join(path, name), sub_content)
        elif isinstance(content, list):
            for file_name in content:
                file_path = os.path.join(path, file_name)
                if not os.path.exists(file_path):
                    with open(file_path, 'w') as f:
                        f.write(f"# Genie AI Phase 5 Component: {file_name}\n")
                    print(f"  - Created: {file_path}")

    create_recursive(root_dir, structure)
    print("\n✅ Phase 5 Scaffolding complete.")

if __name__ == "__main__":
    update_structure_phase5()