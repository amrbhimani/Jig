import sys, time, anyio, json
from mcp import Client
from mcp.client.stdio import StdioServerParameters
EX=sys.argv[1]; extra=sys.argv[2:]
async def main():
    t0=time.perf_counter()
    p = StdioServerParameters(command=sys.executable, args=["-I","-m","jig.cli","mcp",*extra], cwd="/private/tmp/claude-501/s/089762667345/scratchpad")
    async with Client(p) as c:
        t1=time.perf_counter(); print("start+initialize_s", round(t1-t0,3))
        r = await c.call_tool("build", {"part":EX}); print("first_build_s", round(time.perf_counter()-t1,3), "(since spawn", round(time.perf_counter()-t0,3),")")
        for name,base in [("corner_r",3),("tab_h",26),("hole_d",5),("plate_t",5)]:
            ts=[]
            for rep in range(3):
                # alternate back to the default so each timing is a real one-parameter change
                await c.call_tool("build", {"part":EX})
                t=time.perf_counter(); s=f"{name}={base+0.1*rep}"; r = await c.call_tool("build", {"part":EX,"set":[s]}); ts.append(time.perf_counter()-t)
            j=json.loads(r.content[0].text); print(name, "times_s", [round(x,3) for x in ts], "median_s", round(sorted(ts)[1],3), "cached", j["cached_features"], "/", j["features"])
        t=time.perf_counter(); await c.call_tool("build", {"part":EX}); print("all_cached_s", round(time.perf_counter()-t,4))
        print(json.loads((await c.call_tool("server_status",{})).content[0].text)["peak_memory_mb"])
anyio.run(main)
