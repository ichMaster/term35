"""Ask Gemma 4 E2B a few questions in Ukrainian; print answers, speed and memory."""
import os, time, litert_lm as L

L.set_min_log_severity(L.LogSeverity.ERROR)
MODEL = os.path.expanduser("~/llm/models/gemma-4-E2B-it.litertlm")
PROMPTS = [
    ("пояснення", "Поясни двома-трьома реченнями, що таке термінал у Linux."),
    ("переклад", "Переклади українською: \"The battery is almost empty. Save your work and connect the charger before the device shuts down.\""),
    ("граматика", "Виправ помилки в реченні і напиши лише виправлений варіант: \"Я приймав участь у конференції на протязі двох днів і получив багато корисної інформації.\""),
    ("факти", "Яке місто є столицею України, яка річка через нього тече і в якому році Україна проголосила незалежність? Відповідай одним реченням."),
    ("команда", "Напиши команду Linux, яка показує вільне місце на диску, і поясни її одним реченням українською."),
]

def status(key):
    return next(int(l.split()[1]) // 1024 for l in open("/proc/self/status") if l.startswith(key))

def temp():
    return int(open("/sys/class/thermal/thermal_zone0/temp").read()) / 1000

t = time.time()
with L.Engine(MODEL, backend=L.Backend.CPU(thread_count=4) if hasattr(L.Backend, "CPU") else L.interfaces.CPU(thread_count=4),
              max_num_tokens=2048, enable_benchmark=True) as engine:
    print(f"load {time.time() - t:.1f} s", flush=True)
    for name, prompt in PROMPTS:
        with engine.create_conversation(max_output_tokens=110,
                                        thinking_config=L.ThinkingConfig(enable_thinking=False),
                                        sampler_config=L.SamplerConfig(top_k=1, temperature=0.0)) as c:
            t = time.time()
            m = c.send_message(prompt)
            dt = time.time() - t
            b = c.get_benchmark_info()
            text = "".join(p.get("text", "") for p in m["content"]) if isinstance(m["content"], list) else m["content"]
            print(f"\n[{name}] {dt:.1f} s, first token {b.time_to_first_token_in_second:.1f} s, "
                  f"{b.last_decode_token_count} tokens at {b.last_decode_tokens_per_second:.1f}/s, {temp():.0f} C\n{text}", flush=True)
    print(f"\npeak RSS {status('VmHWM')} MB, anonymous {status('RssAnon')} MB, file-backed {status('RssFile')} MB")
