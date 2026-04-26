import React, { useState, useEffect, useMemo } from 'react';

// Icons
const IconChart = () => <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><line x1="18" y1="20" x2="18" y2="10"></line><line x1="12" y1="20" x2="12" y2="4"></line><line x1="6" y1="20" x2="6" y2="14"></line></svg>;
const IconCompanion = () => <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10"></circle><path d="M12 16v-4"></path><path d="M12 8h.01"></path></svg>;
const IconDatabase = () => <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"></ellipse><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"></path><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"></path></svg>;

// Icon for Sync
const IconSync = ({ className = "" }) => <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}><polyline points="23 4 23 10 17 10"></polyline><polyline points="1 20 1 14 7 14"></polyline><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path></svg>;
const IconLog = ({ className = "" }) => <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className={className}><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline><line x1="16" y1="13" x2="8" y2="13"></line><line x1="16" y1="17" x2="8" y2="17"></line><polyline points="10 9 9 9 8 9"></polyline></svg>;

const App = () => {
  const [activeTab, setActiveTab] = useState("companion");
  const [comps, setComps] = useState([]);
  const [championIconMap, setChampionIconMap] = useState({});
  const [isSyncing, setIsSyncing] = useState(false);
  const [dbMatches, setDbMatches] = useState([]);
  const [logs, setLogs] = useState([]);
  const [schedulerJobs, setSchedulerJobs] = useState([]);
  
  // Companion Filters
  const [filterCarry, setFilterCarry] = useState("");
  const [filterItem, setFilterItem] = useState("");

  useEffect(() => {
    fetch('https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/v1/tftchampions.json')
      .then(res => res.json())
      .then(data => {
        const map = {};
        data.forEach(c => {
          if (c.character_record && c.character_record.character_id && c.character_record.squareIconPath) {
            let path = c.character_record.squareIconPath.toLowerCase();
            path = path.replace('/lol-game-data/assets/assets/', 'https://raw.communitydragon.org/latest/plugins/rcp-be-lol-game-data/global/default/assets/');
            map[c.character_record.character_id.toLowerCase()] = path;
          }
        });
        setChampionIconMap(map);
      }).catch(e => console.error("Failed to load CDragon icons", e));
  }, []);

  const getCDragonIconUrl = (carryId, carryName) => {
    if (!carryId) return "";
    const url = championIconMap[carryId.toLowerCase()];
    if (url) return url;
    
    // Fallback to DDragon
    let formattedName = carryName.replace(/['\s]/g, '');
    if (formattedName.toLowerCase() === 'kaisa') formattedName = 'Kaisa';
    if (formattedName.toLowerCase() === 'khazix') formattedName = 'Khazix';
    if (formattedName.toLowerCase() === 'velkoz') formattedName = 'Velkoz';
    return `https://ddragon.leagueoflegends.com/cdn/14.8.1/img/champion/${formattedName}.png`;
  };

  const handleSync = async () => {
    setIsSyncing(true);
    try {
      await fetch('/ingest/crawl?seed_game_name=ZBROJS0N&seed_tag_line=EUW&target_matches=1000', { method: 'POST' });
      alert("Background sync started! Fetching 1000 matches.");
    } catch (e) {
      alert("Failed to start sync.");
    }
    setIsSyncing(false);
  };

  // Fetch Comps (Global)
  useEffect(() => {
    fetch(`/analytics/comps?level=l3&min_games=1&limit=200`)
      .then((res) => res.json())
      .then((json) => setComps(json.data || []))
      .catch((e) => console.error(e));
  }, []);

  // Fetch Logs & Matches
  useEffect(() => {
    if (activeTab === "logs") {
      fetch(`/logs`).then(r => r.json()).then(j => setLogs(j.data || []));
      fetch(`/system/scheduler`).then(r => r.json()).then(j => setSchedulerJobs(j.data || []));
    } else if (activeTab === "matches") {
      fetch(`/analytics/matches`).then(r => r.json()).then(j => setDbMatches(j.data || []));
    }
  }, [activeTab]);

  // Filter Logic for Companion
  const suggestedComps = useMemo(() => {
    return comps.filter(c => {
      const parts = c.signature.split("_");
      const carry = parts[0] || "";
      const isCarryMatch = filterCarry === "" || carry.toLowerCase().includes(filterCarry.toLowerCase());
      
      let items = [];
      for (let i = 1; i < parts.length; i++) {
        if (i + 1 < parts.length && !isNaN(parts[i + 1])) { i++; } 
        else if (isNaN(parts[i])) { items.push(parts[i]); }
      }
      const isItemMatch = filterItem === "" || items.some(item => item.toLowerCase().includes(filterItem.toLowerCase()));
      
      return isCarryMatch && isItemMatch;
    }).slice(0, 8); // Top 8 suggestions
  }, [comps, filterCarry, filterItem]);

  const CompCard = ({ comp }) => {
    const parts = comp.signature.split("_");
    const carry = parts[0];
    let items = [];
    let traits = [];

    for (let i = 1; i < parts.length; i++) {
      if (i + 1 < parts.length && !isNaN(parts[i + 1])) {
        traits.push(`${parts[i]} ${parts[i + 1]}`);
        i++;
      } else if (isNaN(parts[i])) {
        items.push(parts[i]);
      }
    }

    return (
      <div className="bg-slate-900 border border-slate-800 hover:bg-slate-800/50 hover:border-slate-700 shadow-xl rounded-2xl p-6 relative overflow-hidden group cursor-pointer transition-all duration-300 hover:scale-[1.02]">
        <div className="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
          <IconChart />
        </div>
        
        <div className="flex justify-between items-start mb-4">
          <div className="flex items-center gap-4">
            <div className="relative">
              <img 
                src={getCDragonIconUrl(comp.carry_id, carry)} 
                alt={carry} 
                className="w-14 h-14 rounded-xl border border-slate-700 shadow-md object-cover"
                onError={(e) => {
                  e.target.style.display = 'none';
                  e.target.nextElementSibling.style.display = 'flex';
                }}
              />
              <div style={{display: 'none'}} className="w-14 h-14 rounded-xl border border-slate-700 bg-slate-800 items-center justify-center font-bold text-slate-400 text-xs">
                {carry.substring(0, 3).toUpperCase()}
              </div>
            </div>
            <div>
              <h3 className="font-outfit text-2xl font-bold text-white mb-1">{carry}</h3>
              <div className="flex gap-1.5 flex-wrap">
                {items.map((item, i) => (
                  <span key={i} className="px-2 py-0.5 rounded-md bg-white/10 border border-white/5 text-[10px] uppercase tracking-wider font-semibold text-slate-300">
                    {item}
                  </span>
                ))}
              </div>
            </div>
          </div>
          <div className="text-right">
            <div className="text-[10px] uppercase tracking-widest text-slate-400 font-semibold mb-0.5">Win Rate</div>
            <div className="text-xl font-bold text-emerald-400">{comp.win_rate}%</div>
          </div>
        </div>

        <div className="flex flex-wrap gap-1.5 mt-4">
          {traits.map((t, i) => (
            <span key={i} className="px-2 py-1 rounded-lg bg-blue-500/20 text-blue-300 border border-blue-500/30 text-xs font-semibold shadow-sm">
              {t}
            </span>
          ))}
        </div>
        
        <div className="mt-5 pt-4 border-t border-slate-800 flex justify-between items-center text-sm">
          <div className="text-slate-400"><span className="text-white font-medium">{comp.total_games.toLocaleString()}</span> Matches</div>
          <div className="text-slate-400">Avg <span className="text-white font-bold">{comp.avg_placement}</span></div>
        </div>
      </div>
    );
  };

  return (
    <div className="flex h-screen overflow-hidden text-slate-200 bg-transparent">
      
      {/* Sleek Sidebar */}
      <div className="w-20 md:w-64 bg-slate-900 border-r border-slate-800 flex flex-col shrink-0 z-10 transition-all duration-300">
        <div className="p-6 md:p-8 flex justify-center md:justify-start items-center">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-gold-400 to-amber-600 flex items-center justify-center shadow-lg shadow-gold-500/20">
            <svg xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="text-slate-900"><polygon points="12 2 2 7 12 12 22 7 12 2"></polygon><polyline points="2 17 12 22 22 17"></polyline><polyline points="2 12 12 17 22 12"></polyline></svg>
          </div>
          <h1 className="hidden md:block text-2xl font-outfit font-bold text-white ml-3 tracking-wide">
            Insight
          </h1>
        </div>

        <nav className="flex-1 px-4 space-y-2 mt-4">
          <button onClick={() => setActiveTab("companion")} className={`w-full flex items-center justify-center md:justify-start gap-4 px-4 py-3.5 rounded-xl text-sm font-medium transition-all ${activeTab === "companion" ? "bg-white/10 text-white shadow-inner border border-white/10" : "text-slate-400 hover:bg-white/5 hover:text-slate-200"}`}>
            <IconCompanion /> <span className="hidden md:block font-outfit text-base">Companion</span>
          </button>
          <button onClick={() => setActiveTab("tierlist")} className={`w-full flex items-center justify-center md:justify-start gap-4 px-4 py-3.5 rounded-xl text-sm font-medium transition-all ${activeTab === "tierlist" ? "bg-white/10 text-white shadow-inner border border-white/10" : "text-slate-400 hover:bg-white/5 hover:text-slate-200"}`}>
            <IconChart /> <span className="hidden md:block font-outfit text-base">Tier List</span>
          </button>
          <button onClick={() => setActiveTab("matches")} className={`w-full flex items-center justify-center md:justify-start gap-4 px-4 py-3.5 rounded-xl text-sm font-medium transition-all ${activeTab === "matches" ? "bg-white/10 text-white shadow-inner border border-white/10" : "text-slate-400 hover:bg-white/5 hover:text-slate-200"}`}>
            <IconDatabase /> <span className="hidden md:block font-outfit text-base">Matches DB</span>
          </button>
          <button onClick={() => setActiveTab("logs")} className={`w-full flex items-center justify-center md:justify-start gap-4 px-4 py-3.5 rounded-xl text-sm font-medium transition-all ${activeTab === "logs" ? "bg-white/10 text-white shadow-inner border border-white/10" : "text-slate-400 hover:bg-white/5 hover:text-slate-200"}`}>
            <IconLog /> <span className="hidden md:block font-outfit text-base">System Logs</span>
          </button>
        </nav>
        
        <div className="p-4 mt-auto mb-4">
          <button 
            onClick={handleSync}
            disabled={isSyncing}
            className={`w-full flex items-center justify-center md:justify-start gap-3 px-4 py-3 rounded-xl text-sm font-bold transition-all bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 hover:bg-emerald-500/30 ${isSyncing ? "opacity-50 cursor-not-allowed" : ""}`}
          >
            <IconSync className={isSyncing ? "animate-spin" : ""} /> 
            <span className="hidden md:block font-outfit">{isSyncing ? "Syncing..." : "Sync Data"}</span>
          </button>
        </div>
      </div>

      {/* Main Content */}
      <div className="flex-1 overflow-auto p-6 md:p-12 z-0 relative">
        
        {activeTab === "companion" && (
          <div className="max-w-6xl mx-auto animation-fade-in">
            <header className="mb-12">
              <h2 className="text-4xl md:text-5xl font-outfit font-extrabold text-transparent bg-clip-text bg-gradient-to-r from-white to-slate-400 mb-4">
                What should I play?
              </h2>
              <p className="text-slate-400 text-lg">Input your current board state to discover the optimal pivots.</p>
            </header>

            {/* Pivot Input Area */}
            <div className="bg-slate-900 border border-slate-800 rounded-3xl p-8 mb-12 flex flex-col md:flex-row gap-6 items-center shadow-lg">
              <div className="flex-1 w-full relative">
                <label className="absolute -top-3 left-4 bg-slate-900/80 px-2 text-xs font-semibold text-gold-400 uppercase tracking-widest rounded">Target Carry</label>
                <input 
                  type="text" 
                  value={filterCarry}
                  onChange={(e) => setFilterCarry(e.target.value)}
                  placeholder="e.g. Yasuo, KaiSa..." 
                  className="w-full bg-slate-900/50 border border-white/10 focus:border-gold-400/50 rounded-2xl p-4 pl-5 text-white outline-none transition-all placeholder:text-slate-600"
                />
              </div>
              
              <div className="flex items-center justify-center w-8 h-8 rounded-full bg-white/5 text-slate-500 font-bold shrink-0">
                +
              </div>

              <div className="flex-1 w-full relative">
                <label className="absolute -top-3 left-4 bg-slate-900/80 px-2 text-xs font-semibold text-blue-400 uppercase tracking-widest rounded">Core Items</label>
                <input 
                  type="text" 
                  value={filterItem}
                  onChange={(e) => setFilterItem(e.target.value)}
                  placeholder="e.g. InfinityEdge, Guinsoos..." 
                  className="w-full bg-slate-900/50 border border-white/10 focus:border-blue-400/50 rounded-2xl p-4 pl-5 text-white outline-none transition-all placeholder:text-slate-600"
                />
              </div>
            </div>

            {/* Suggested Pivots Grid */}
            <div>
              <h3 className="text-xl font-outfit font-bold text-white mb-6 flex items-center gap-2">
                <span className="w-2 h-6 bg-gold-500 rounded-full inline-block"></span>
                Top Pivot Suggestions
              </h3>
              
              {suggestedComps.length > 0 ? (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                  {suggestedComps.map((comp, idx) => (
                    <CompCard key={idx} comp={comp} />
                  ))}
                </div>
              ) : (
                <div className="bg-slate-900 border border-slate-800 rounded-2xl p-12 text-center text-slate-400 border-dashed">
                  No comps found matching your current state. Try relaxing your filters.
                </div>
              )}
            </div>
          </div>
        )}

        {activeTab === "tierlist" && (
          <div className="max-w-6xl mx-auto animation-fade-in">
             <header className="mb-12">
              <h2 className="text-4xl md:text-5xl font-outfit font-extrabold text-white mb-4">
                Meta Tier List
              </h2>
              <p className="text-slate-400 text-lg">The absolute best compositions dominating the current patch.</p>
            </header>
            
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {comps.slice(0, 10).map((comp, idx) => (
                <CompCard key={idx} comp={comp} />
              ))}
            </div>
          </div>
        )}

        {activeTab === "matches" && (
          <div className="max-w-6xl mx-auto animation-fade-in">
            <header className="mb-12">
              <h2 className="text-4xl md:text-5xl font-outfit font-extrabold text-white mb-4">Matches Database</h2>
              <p className="text-slate-400 text-lg">Recent matches ingested by the crawler.</p>
            </header>
            <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 shadow-xl overflow-x-auto">
              <table className="w-full text-left border-collapse min-w-[600px]">
                <thead>
                  <tr className="text-slate-400 border-b border-slate-800">
                    <th className="py-4 px-4 font-semibold text-sm">Match ID</th>
                    <th className="py-4 px-4 font-semibold text-sm">Patch</th>
                    <th className="py-4 px-4 font-semibold text-sm">Region</th>
                    <th className="py-4 px-4 font-semibold text-sm">Date</th>
                  </tr>
                </thead>
                <tbody>
                  {dbMatches.length === 0 ? (
                    <tr><td colSpan="4" className="py-8 text-center text-slate-500">No matches found.</td></tr>
                  ) : (
                    dbMatches.map((m, i) => (
                      <tr key={i} className="border-b border-slate-800/50 hover:bg-slate-800/30 transition-colors">
                        <td className="py-4 px-4 text-white font-medium text-sm">{m.match_id}</td>
                        <td className="py-4 px-4 text-slate-300 text-sm">{m.patch}</td>
                        <td className="py-4 px-4 text-slate-300 text-sm uppercase">{m.region}</td>
                        <td className="py-4 px-4 text-slate-400 text-sm">{new Date(m.datetime).toLocaleString()}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {activeTab === "logs" && (
          <div className="max-w-6xl mx-auto animation-fade-in">
            <header className="mb-12">
              <h2 className="text-4xl md:text-5xl font-outfit font-extrabold text-white mb-4">System Logs</h2>
              <p className="text-slate-400 text-lg">Monitor the background data ingestion tasks and scheduled jobs.</p>
            </header>

            <h3 className="text-xl font-outfit font-bold text-white mb-6 flex items-center gap-2">
                <span className="w-2 h-6 bg-blue-500 rounded-full inline-block"></span>
                Active Scheduled Tasks
            </h3>
            <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 shadow-xl overflow-x-auto mb-10">
              <table className="w-full text-left border-collapse min-w-[600px]">
                <thead>
                  <tr className="text-slate-400 border-b border-slate-800">
                    <th className="py-4 px-4 font-semibold text-sm">Job ID</th>
                    <th className="py-4 px-4 font-semibold text-sm">Next Run Time</th>
                    <th className="py-4 px-4 font-semibold text-sm">Status</th>
                  </tr>
                </thead>
                <tbody>
                  {schedulerJobs.length === 0 ? (
                    <tr><td colSpan="3" className="py-8 text-center text-slate-500">No scheduled jobs.</td></tr>
                  ) : (
                    schedulerJobs.map((job, i) => (
                      <tr key={i} className="border-b border-slate-800/50 hover:bg-slate-800/30 transition-colors">
                        <td className="py-4 px-4 text-white font-medium text-sm">{job.id}</td>
                        <td className="py-4 px-4 text-slate-400 text-sm">{job.next_run_time ? new Date(job.next_run_time).toLocaleString() : 'N/A'}</td>
                        <td className="py-4 px-4 text-sm">
                          <span className={`px-2 py-1 rounded-md text-xs font-bold ${job.pending ? 'bg-amber-500/20 text-amber-400' : 'bg-emerald-500/20 text-emerald-400'}`}>
                            {job.pending ? 'Pending' : 'Active'}
                          </span>
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>

            <h3 className="text-xl font-outfit font-bold text-white mb-6 flex items-center gap-2">
                <span className="w-2 h-6 bg-gold-500 rounded-full inline-block"></span>
                Recent Ingestion Runs
            </h3>
            <div className="bg-slate-900 border border-slate-800 rounded-3xl p-6 shadow-xl overflow-x-auto">
              <table className="w-full text-left border-collapse min-w-[600px]">
                <thead>
                  <tr className="text-slate-400 border-b border-slate-800">
                    <th className="py-4 px-4 font-semibold text-sm">Timestamp</th>
                    <th className="py-4 px-4 font-semibold text-sm">Target/Seed</th>
                    <th className="py-4 px-4 font-semibold text-sm">Status</th>
                    <th className="py-4 px-4 font-semibold text-sm">Progress</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.length === 0 ? (
                    <tr><td colSpan="4" className="py-8 text-center text-slate-500">No logs found.</td></tr>
                  ) : (
                    logs.map((log, i) => (
                      <tr key={i} className="border-b border-slate-800/50 hover:bg-slate-800/30 transition-colors">
                        <td className="py-4 px-4 text-slate-400 text-sm">{new Date(log.timestamp).toLocaleString()}</td>
                        <td className="py-4 px-4 text-white font-medium text-sm">{log.player_name}</td>
                        <td className="py-4 px-4 text-sm">
                          <span className={`px-2 py-1 rounded-md text-xs font-bold ${log.status === 'Completed' ? 'bg-emerald-500/20 text-emerald-400' : log.status === 'In Progress' ? 'bg-blue-500/20 text-blue-400' : 'bg-red-500/20 text-red-400'}`}>
                            {log.status}
                          </span>
                        </td>
                        <td className="py-4 px-4 text-slate-300 text-sm">{log.matches_processed} / {log.matches_requested}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

export default App;
