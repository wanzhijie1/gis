import base64
import urllib.request
import json
import time

# NSGA-II Chinese only
nsga2_code_cn = """graph TD
    Start([开始]) --> Init[初始化种群]
    Init --> Eval[计算目标函数]
    Eval --> Sort[快速非支配排序]
    Sort --> Crowd[计算拥挤度距离]
    Crowd --> Select[锦标赛选择]
    Select --> Cross[交叉与变异]
    Cross --> Offspring[生成子代]
    Offspring --> Combine[合并父代与子代]
    Combine --> Sort2[再次排序与筛选]
    Sort2 --> Term{满足终止条件?}
    Term -- 否 --> Select
    Term -- 是 --> Output([输出 Pareto 最优解集])
    Output --> End([结束])"""

# GA-PSO Chinese only
ga_pso_code_cn = """graph TD
    Start([开始]) --> Init[初始化粒子群]
    Init --> Eval[计算适应度 LCOE]
    Eval --> Pbest[更新个体最优 pbest]
    Pbest --> Gbest[更新全局最优 gbest]
    Gbest --> Term{满足终止条件?}
    Term -- 是 --> Output([输出最优布局])
    Output --> End([结束])
    Term -- 否 --> PSO[更新速度与位置]
    PSO --> Repair[边界与间距约束修复]
    Repair --> GA[遗传操作 交叉与变异]
    GA --> EvalOff[评估新种群]
    EvalOff --> UpdatePop[更新种群]
    UpdatePop --> Eval"""

def download_chart(code, filename):
    # Use the /p/ endpoint with JSON state for better compatibility with unicode/chinese
    state = {
        "code": code,
        "mermaid": {
            "theme": "default",
            "flowchart": {"htmlLabels": False} # Sometimes helps with rendering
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
        return False

print("Starting Chinese flowchart download...")
s1 = download_chart(nsga2_code_cn, "nsga2_flowchart_cn.png")
time.sleep(1) # Be nice to the server
s2 = download_chart(ga_pso_code_cn, "ga_pso_flowchart_cn.png")

if s1 and s2:
    print("DONE")
else:
    print("FAILED")
