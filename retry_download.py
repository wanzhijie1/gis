import base64
import urllib.request
import json

ga_pso_code = """graph TD
    Start([开始 Start]) --> Init[初始化粒子群 Initialize Particles]
    Init --> Eval[计算适应度 LCOE Evaluate Fitness]
    Eval --> Pbest[更新个体最优 pbest]
    Pbest --> Gbest[更新全局最优 gbest]
    Gbest --> Term{满足终止条件 Max Iter}
    Term -- 是 Yes --> Output([输出最优布局 Output Best Layout])
    Output --> End([结束 End])
    Term -- 否 No --> PSO[更新速度与位置 PSO Update]
    PSO --> Repair[边界与间距约束修复 Constraint Repair]
    Repair --> GA[遗传操作 交叉与变异 GA Operations]
    GA --> EvalOff[评估新种群 Evaluate New Population]
    EvalOff --> UpdatePop[更新种群 Update Population]
    UpdatePop --> Eval"""

def download_chart_robust(code, filename):
    # Use the /p/ endpoint with JSON state
    state = {
        "code": code,
        "mermaid": {
            "theme": "default"
        }
    }
    json_str = json.dumps(state)
    graphbytes = json_str.encode("utf8")
    base64_bytes = base64.urlsafe_b64encode(graphbytes)
    base64_string = base64_bytes.decode("ascii")
    
    url = "https://mermaid.ink/img/p/" + base64_string
    
    print(f"Downloading {filename} from {url}...")
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response, open(filename, 'wb') as out_file:
            out_file.write(response.read())
        print(f"Successfully saved {filename}")
        return True
    except Exception as e:
        print(f"Failed to download {filename}: {e}")
        # Try without the /p/ prefix if that fails, just in case
        return False

print("Retrying GA-PSO download...")
# I removed some special chars like colons inside labels just in case
success = download_chart_robust(ga_pso_code, "ga_pso_flowchart.png")

if success:
    print("DONE")
else:
    print("FAILED")
