import base64
import urllib.request
import json

nsga2_code = """graph TD
    Start([开始 Start]) --> Init[初始化种群 Initialize Population]
    Init --> Eval[计算目标函数 Evaluate Objectives]
    Eval --> Sort[快速非支配排序 Fast Non-dominated Sorting]
    Sort --> Crowd[计算拥挤度距离 Crowding Distance]
    Crowd --> Select[锦标赛选择 Tournament Selection]
    Select --> Cross[交叉与变异 Crossover & Mutation]
    Cross --> Offspring[生成子代 Offspring]
    Offspring --> Combine[合并父代与子代 Combine Population]
    Combine --> Sort2[再次排序与筛选 Re-sort & Select Top N]
    Sort2 --> Term{满足终止条件? Max Gen}
    Term -- 否 No --> Select
    Term -- 是 Yes --> Output([输出 Pareto 最优解集])
    Output --> End([结束 End])"""

ga_pso_code = """graph TD
    Start([开始 Start]) --> Init[初始化粒子群 Initialize Particles]
    Init --> Eval[计算适应度 (LCOE) Evaluate Fitness]
    Eval --> Pbest[更新个体最优 pbest]
    Pbest --> Gbest[更新全局最优 gbest]
    Gbest --> Term{满足终止条件? Max Iter}
    Term -- 是 Yes --> Output([输出最优布局 Output Best Layout])
    Output --> End([结束 End])
    
    Term -- 否 No --> PSO[更新速度与位置 PSO Update]
    PSO --> Repair[边界与间距约束修复 Constraint Repair]
    Repair --> GA[遗传操作: 交叉与变异 GA Operations]
    GA --> EvalOff[评估新种群 Evaluate New Population]
    EvalOff --> UpdatePop[更新种群 Update Population]
    UpdatePop --> Eval"""

def download_chart(code, filename):
    # Prepare the state for mermaid.ink
    state = {
        "code": code,
        "mermaid": {
            "theme": "default",
            "securityLevel": "loose"
        }
    }
    json_str = json.dumps(state)
    graphbytes = json_str.encode("utf8")
    base64_bytes = base64.urlsafe_b64encode(graphbytes)
    base64_string = base64_bytes.decode("ascii")
    
    # Use the /p/ endpoint for processing JSON state (better control)
    # Or simple /img/ for raw code. Let's try raw code first as it's simpler for the ink service usually.
    # Re-encoding just the code string for /img/ endpoint
    graphbytes_simple = code.encode("utf8")
    base64_bytes_simple = base64.urlsafe_b64encode(graphbytes_simple)
    base64_string_simple = base64_bytes_simple.decode("ascii")
    
    url = "https://mermaid.ink/img/" + base64_string_simple
    
    print(f"Downloading {filename} from {url}...")
    try:
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as response, open(filename, 'wb') as out_file:
            out_file.write(response.read())
        print(f"Successfully saved {filename}")
        return True
    except Exception as e:
        print(f"Failed to download {filename}: {e}")
        return False

print("Starting download...")
s1 = download_chart(nsga2_code, "nsga2_flowchart.png")
s2 = download_chart(ga_pso_code, "ga_pso_flowchart.png")

if s1 and s2:
    print("DONE")
else:
    print("FAILED")
