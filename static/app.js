// -------------------------------------------------------------
// Swing Stock Catalyst Terminal Client Controller
// -------------------------------------------------------------

document.addEventListener("DOMContentLoaded", () => {
    let currentReportData = null;
    let currentKbData = null;
    let allArchivesList = [];

    // Elements
    const sidebar = document.getElementById("sidebar");
    const sidebarToggleBtn = document.getElementById("sidebar-toggle-btn");
    const menuBtn = document.getElementById("menu-btn");
    const universalSearch = document.getElementById("universal-search");
    const btnGenerateReport = document.getElementById("btn-generate-report");
    const archiveListContainer = document.getElementById("archive-list-container");
    const scannerOverlay = document.getElementById("scanner-overlay");
    const terminalLog = document.getElementById("terminal-log");

    // Tabs
    const btnTabReport = document.getElementById("btn-tab-report");
    const btnTabKnowledgebase = document.getElementById("btn-tab-knowledgebase");
    const reportViewWrapper = document.getElementById("report-view-wrapper");
    const knowledgebaseViewWrapper = document.getElementById("knowledgebase-view-wrapper");

    // Collapsible Sidebar
    sidebarToggleBtn.addEventListener("click", () => {
        sidebar.classList.toggle("collapsed");
        sidebarToggleBtn.textContent = sidebar.classList.contains("collapsed") ? "▶" : "◀";
    });

    menuBtn.addEventListener("click", () => {
        sidebar.classList.toggle("open");
    });

    // Tab Navigation
    btnTabReport.addEventListener("click", () => {
        btnTabReport.classList.add("active");
        btnTabKnowledgebase.classList.remove("active");
        reportViewWrapper.classList.remove("hidden");
        knowledgebaseViewWrapper.classList.add("hidden");
    });

    btnTabKnowledgebase.addEventListener("click", () => {
        btnTabKnowledgebase.classList.add("active");
        btnTabReport.classList.remove("active");
        knowledgebaseViewWrapper.classList.remove("hidden");
        reportViewWrapper.classList.add("hidden");
        loadKnowledgebase();
    });

    // Universal Search handler: filters archives sidebar, current report view, AND knowledgebase view
    universalSearch.addEventListener("input", (e) => {
        const query = e.target.value.toLowerCase().trim();
        
        // 1. Filter the daily archives list in the sidebar
        filterArchivesSidebar(query);

        // 2. Filter the active report view components
        if (currentReportData) {
            filterReportData(query);
        }

        // 3. Filter the knowledge base section (if populated)
        filterKbData(query);
    });

    // Run Daily Scan
    btnGenerateReport.addEventListener("click", () => {
        runDailyScan();
    });

    // Initial Load
    loadArchives();

    // ---------------------------------------------------------
    // API & Load Functions
    // ---------------------------------------------------------

    async function loadArchives(selectDate = null) {
        try {
            const res = await fetch("/api/reports");
            const archives = await res.json();
            allArchivesList = archives; // cache locally for instant search
            
            renderArchivesSidebar(archives, selectDate);
        } catch (err) {
            console.error("Error loading archives:", err);
        }
    }

    function renderArchivesSidebar(archives, selectDate = null) {
        archiveListContainer.innerHTML = "";
        
        if (archives.length === 0) {
            archiveListContainer.innerHTML = "<p style='padding: 10px; color: rgba(255,255,255,0.4)'>No reports archived</p>";
            return;
        }

        archives.forEach((item, idx) => {
            const li = document.createElement("li");
            li.className = "archive-item";
            li.setAttribute("data-date", item.date);
            li.innerHTML = `
                <div>
                    <strong>${item.date}</strong>
                    <div class="archive-meta">${item.positive_count} Pos / ${item.negative_count} Neg</div>
                </div>
                <button class="delete-archive-btn" data-date="${item.date}">✕</button>
            `;
            
            li.addEventListener("click", (e) => {
                if (e.target.classList.contains("delete-archive-btn")) return;
                document.querySelectorAll(".archive-item").forEach(el => el.classList.remove("active"));
                li.classList.add("active");
                fetchReport(item.date);
            });

            const delBtn = li.querySelector(".delete-archive-btn");
            delBtn.addEventListener("click", (e) => {
                e.stopPropagation();
                if (confirm(`Are you sure you want to delete the report for ${item.date}?`)) {
                    deleteReport(item.date);
                }
            });

            archiveListContainer.appendChild(li);
            
            if (selectDate) {
                if (item.date === selectDate) {
                    li.classList.add("active");
                    fetchReport(item.date);
                }
            } else if (idx === 0) {
                li.classList.add("active");
                fetchReport(item.date);
            }
        });
    }

    async function fetchReport(date) {
        try {
            const res = await fetch(`/api/reports/${date}`);
            const data = await res.json();
            currentReportData = data;
            renderReport(data);
            
            // Re-apply current search query to the freshly loaded report
            const query = universalSearch.value.toLowerCase().trim();
            if (query !== "") {
                filterReportData(query);
            }
        } catch (err) {
            console.error("Error fetching report:", err);
        }
    }

    async function deleteReport(date) {
        try {
            const res = await fetch(`/api/reports/${date}`, { method: "DELETE" });
            if (res.ok) {
                loadArchives();
            }
        } catch (err) {
            console.error("Error deleting report:", err);
        }
    }

    async function loadKnowledgebase() {
        try {
            const res = await fetch("/api/knowledgebase");
            const data = await res.json();
            currentKbData = data;
            renderKnowledgebase(data);
            
            // Re-apply current search query to knowledge base table
            const query = universalSearch.value.toLowerCase().trim();
            if (query !== "") {
                filterKbData(query);
            }
        } catch (err) {
            console.error("Error loading knowledgebase:", err);
        }
    }

    // ---------------------------------------------------------
    // Render Functions
    // ---------------------------------------------------------

    function renderReport(data) {
        document.getElementById("report-date-value").textContent = data.date;
        document.getElementById("report-cutoff-value").textContent = data.cutoff;
        
        // Section 1 Statistics
        document.getElementById("stats-total-screened").textContent = data.total_screened;
        document.getElementById("stats-positive").textContent = data.positive_count;
        document.getElementById("stats-negative").textContent = data.negative_count;

        // Section 2 Decision Matrix
        const matrixBody = document.querySelector("#decision-matrix-table tbody");
        matrixBody.innerHTML = "";
        data.matrix.forEach(row => {
            const tr = document.createElement("tr");
            tr.setAttribute("data-symbol", row.symbol.toLowerCase());
            
            let actionBadge = `<span class="badge badge-positive">BUY</span>`;
            if (row.action === "REDUCE") actionBadge = `<span class="badge badge-negative">REDUCE</span>`;
            if (row.action === "WAIT") actionBadge = `<span class="badge badge-wait">WAIT</span>`;
            if (row.action === "ACCUMULATE") actionBadge = `<span class="badge badge-positive">ACCUMULATE</span>`;

            tr.innerHTML = `
                <td><strong>${row.symbol}</strong></td>
                <td>${actionBadge}</td>
                <td class="font-mono">${row.entry}</td>
                <td class="font-mono">${row.target}</td>
                <td class="font-mono">${row.stop}</td>
                <td class="font-mono">${row.conviction}/10</td>
            `;
            matrixBody.appendChild(tr);
        });

        // Section 3 Positive Catalysts
        const positiveContainer = document.getElementById("positive-catalysts-container");
        positiveContainer.innerHTML = "";
        data.positive.forEach(item => {
            const card = document.createElement("div");
            card.className = "stock-card";
            card.setAttribute("data-symbol", item.symbol.toLowerCase());
            card.setAttribute("data-sector", item.sector.toLowerCase());
            card.setAttribute("data-industry", item.industry.toLowerCase());
            card.setAttribute("data-catalyst", item.catalyst.toLowerCase());
            
            card.innerHTML = `
                <div class="stock-card-header">
                    <div class="stock-title">
                        <h4>${item.name}</h4>
                        <span class="stock-symbol">${item.symbol}</span>
                    </div>
                    <div class="stock-cmp">CMP: ₹${item.cmp}</div>
                </div>
                <div class="catalyst-alert-box positive-bg">
                    🎯 Catalyst: ${item.catalyst}
                </div>
                <div class="details-grid">
                    <div class="details-left">
                        <h5>A. Core Impact Analysis</h5>
                        <div class="impact-list">
                            <div class="impact-item"><span class="impact-label">Revenue Accretion:</span> <span class="impact-value">${item.revenue_impact}</span></div>
                            <div class="impact-item"><span class="impact-label">PAT Margin Impact:</span> <span class="impact-value">${item.pat_impact}</span></div>
                            <div class="impact-item"><span class="impact-label">Timeline:</span> <span class="impact-value">${item.timeline}</span></div>
                            <div class="impact-item"><span class="impact-label">Probability & Execution Risk:</span> <span class="impact-value">${item.prob_risk}</span></div>
                        </div>
                        
                        <h5>B. EPS Revision Model (FY27 Run-Rate)</h5>
                        <table class="research-table" style="font-size:11px; margin-bottom: 20px;">
                            <thead>
                                <tr>
                                    <th>METRIC</th>
                                    <th>BEFORE (TTM)</th>
                                    <th>AFTER (REVISED)</th>
                                    <th>CHANGE (%)</th>
                                </tr>
                            </thead>
                            <tbody>
                                <tr>
                                    <td>Revenue (Cr)</td>
                                    <td class="font-mono">₹${item.forecasts.revenue_before.toFixed(2)}</td>
                                    <td class="font-mono">₹${item.forecasts.revenue_after.toFixed(2)}</td>
                                    <td class="font-mono">${item.forecasts.revenue_change.toFixed(2)}%</td>
                                </tr>
                                <tr>
                                    <td>PAT (Cr)</td>
                                    <td class="font-mono">₹${item.forecasts.pat_before.toFixed(2)}</td>
                                    <td class="font-mono">₹${item.forecasts.pat_after.toFixed(2)}</td>
                                    <td class="font-mono">${item.forecasts.pat_change.toFixed(2)}%</td>
                                </tr>
                                <tr>
                                    <td>EPS</td>
                                    <td class="font-mono">₹${item.forecasts.eps_before.toFixed(2)}</td>
                                    <td class="font-mono">₹${item.forecasts.eps_after.toFixed(2)}</td>
                                    <td class="font-mono">${item.forecasts.eps_change.toFixed(2)}%</td>
                                </tr>
                            </tbody>
                        </table>
                    </div>
                    <div class="details-right">
                        <h5>C. Catalyst Quality Score</h5>
                        <div class="quality-score-chart">
                            <div class="score-header">
                                <span class="score-label">OVERALL RATING</span>
                                <span class="score-value">${item.score.total}/100</span>
                            </div>
                            <div class="score-bar-bg">
                                <div class="score-bar-fill" style="width: ${item.score.total}%"></div>
                            </div>
                            <p class="reaction-text" style="font-size:10px; margin-top:5px;">Score: 85+ Institutional, 70-85 High Probability</p>
                        </div>
                        
                        <h5>D. Expectation & Historical Reaction</h5>
                        <div class="reaction-container">
                            <div class="reaction-block">
                                <span class="reaction-label">Expectation:</span>
                                <span class="reaction-desc">${item.reaction.expectation}</span>
                            </div>
                            <div class="reaction-block">
                                <span class="reaction-label">Implication:</span>
                                <span class="reaction-desc">${item.reaction.implication}</span>
                            </div>
                            <div class="reaction-block">
                                <span class="reaction-label">History:</span>
                                <span class="reaction-desc italic">${item.reaction.history}</span>
                            </div>
                        </div>
                    </div>
                </div>
            `;
            positiveContainer.appendChild(card);
        });

        // Section 4 Negative Catalysts
        const negativeContainer = document.getElementById("negative-catalysts-container");
        negativeContainer.innerHTML = "";
        data.negative.forEach(item => {
            const card = document.createElement("div");
            card.className = "stock-card";
            card.setAttribute("data-symbol", item.symbol.toLowerCase());
            card.setAttribute("data-sector", item.sector.toLowerCase());
            card.setAttribute("data-industry", item.industry.toLowerCase());
            card.setAttribute("data-catalyst", item.catalyst.toLowerCase());
            
            card.innerHTML = `
                <div class="stock-card-header">
                    <div class="stock-title">
                        <h4>${item.name}</h4>
                        <span class="stock-symbol">${item.symbol}</span>
                    </div>
                    <div class="stock-cmp">CMP: ₹${item.cmp}</div>
                </div>
                <div class="catalyst-alert-box negative-bg">
                    ⚠️ Negative Catalyst: ${item.catalyst}
                </div>
                <div class="details-grid">
                    <div class="details-left">
                        <div class="impact-list">
                            <div class="impact-item"><span class="impact-label">Estimated Margin Accretion / Downside:</span> <span class="impact-value">${item.pat_downside}</span></div>
                            <div class="impact-item"><span class="impact-label">Multiple Compression Risk:</span> <span class="impact-value">${item.multiple_compression}</span></div>
                            <div class="impact-item"><span class="impact-label">Support / Downside Levels:</span> <span class="impact-value">${item.downside_levels}</span></div>
                            <div class="impact-item"><span class="impact-label">Action Recommendation:</span> <span class="impact-value" style="color:var(--negative)">${item.action_rec}</span></div>
                        </div>
                    </div>
                </div>
            `;
            negativeContainer.appendChild(card);
        });

        // Section 5 Screened Watchlist Table with % changes
        const watchlistBody = document.querySelector("#screened-watchlist-table tbody");
        watchlistBody.innerHTML = "";
        if (data.screened_list && data.screened_list.length > 0) {
            data.screened_list.forEach(row => {
                const tr = document.createElement("tr");
                tr.setAttribute("data-symbol", row.symbol.toLowerCase());
                
                // Color formatting for price and volume changes
                const priceChgColor = row.price_change_pct >= 0 ? "var(--positive)" : "var(--negative)";
                const volChgColor = row.volume_change_pct >= 0 ? "var(--positive)" : "var(--negative)";
                const priceSign = row.price_change_pct >= 0 ? "+" : "";
                const volSign = row.volume_change_pct >= 0 ? "+" : "";

                tr.innerHTML = `
                    <td><strong>${row.symbol}</strong></td>
                    <td>${row.name}</td>
                    <td class="font-mono">₹${row.price.toFixed(2)}</td>
                    <td class="font-mono" style="color: ${priceChgColor}; font-weight: 600;">${priceSign}${row.price_change_pct.toFixed(2)}%</td>
                    <td class="font-mono">${row.volume}</td>
                    <td class="font-mono" style="color: ${volChgColor}; font-weight: 600;">${volSign}${row.volume_change_pct.toFixed(2)}%</td>
                `;
                watchlistBody.appendChild(tr);
            });
        } else {
            watchlistBody.innerHTML = `<tr><td colspan="6" style="text-align:center; color:var(--text-secondary);">No screened stocks listed for this date.</td></tr>`;
        }
    }

    function renderKnowledgebase(kbList) {
        const kbBody = document.querySelector("#knowledgebase-data-table tbody");
        kbBody.innerHTML = "";
        
        if (kbList.length === 0) {
            kbBody.innerHTML = `<tr><td colspan="9" style="text-align:center; color:var(--text-secondary);">No entries in knowledgebase</td></tr>`;
            return;
        }

        kbList.forEach(row => {
            const tr = document.createElement("tr");
            tr.setAttribute("data-symbol", row.symbol.toLowerCase());
            tr.setAttribute("data-catalyst", row.catalyst.toLowerCase());
            
            let actionBadge = `<span class="badge badge-positive">BUY</span>`;
            if (row.action === "REDUCE") actionBadge = `<span class="badge badge-negative">REDUCE</span>`;
            if (row.action === "WAIT") actionBadge = `<span class="badge badge-wait">WAIT</span>`;
            if (row.action === "ACCUMULATE") actionBadge = `<span class="badge badge-positive">ACCUMULATE</span>`;

            tr.innerHTML = `
                <td><strong>${row.symbol}</strong></td>
                <td>${row.reco_date}</td>
                <td>${actionBadge}</td>
                <td class="font-mono">${row.entry}</td>
                <td class="font-mono">${row.target}</td>
                <td class="font-mono">${row.stop}</td>
                <td class="font-mono">₹${row.reco_price.toFixed(2)}</td>
                <td class="font-mono" style="color: var(--accent-burgundy); font-weight:700;">₹${row.cmp.toFixed(2)}</td>
                <td style="max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${row.catalyst}">${row.catalyst}</td>
            `;
            kbBody.appendChild(tr);
        });
    }

    // ---------------------------------------------------------
    // Interactive Scanning Simulator
    // ---------------------------------------------------------

    function runDailyScan() {
        scannerOverlay.classList.remove("hidden");
        terminalLog.innerHTML = "";
        
        const logs = [
            "> Initializing Model Context Protocol client session...",
            "> Connection established successfully with tapetide.com server",
            "> Fetching real-time market movers (get_trending_stocks)...",
            "> Scanning latest regulatory filings and BSE/NSE announcements (get_market_news)...",
            "> Found potential catalysts in Auto, Infrastructure, and Financial sectors",
            "> Querying target stock fundamentals and financial ratios (get_company_profile)...",
            "> Extracting annual sales, P&L statements, and analyst expectations (get_financials)...",
            "> Executing targeted Web Search validation for contract sizes and JVs...",
            "> DuckDuckGo returned verified slump sale values and solar contract parameters",
            "> Quantifying PAT & Revenue accretion ratios relative to historical run-rates...",
            "> Formulating Citi/UBS style revised EPS estimates...",
            "> Generation complete. Archiving daily intelligence report...",
            "> Updating historical Knowledgebase database logs (knowledge_base.json)..."
        ];

        let index = 0;
        const interval = setInterval(() => {
            if (index < logs.length) {
                const line = document.createElement("p");
                line.className = "log-line";
                line.textContent = logs[index];
                terminalLog.appendChild(line);
                terminalLog.scrollTop = terminalLog.scrollHeight;
                index++;
            } else {
                clearInterval(interval);
                triggerBackendGeneration();
            }
        }, 800);
    }

    async function triggerBackendGeneration() {
        try {
            const res = await fetch("/api/generate", { method: "POST" });
            const newReport = await res.json();
            
            if (newReport.error) {
                alert("Scan failed: " + newReport.error);
                scannerOverlay.classList.add("hidden");
                return;
            }

            scannerOverlay.classList.add("hidden");
            loadArchives(newReport.date);
        } catch (err) {
            console.error("Scan API Error:", err);
            alert("Connection error executing scan.");
            scannerOverlay.classList.add("hidden");
        }
    }

    // ---------------------------------------------------------
    // Universal Search Filtering Functions
    // ---------------------------------------------------------

    function filterArchivesSidebar(query) {
        const items = document.querySelectorAll(".archive-item");
        items.forEach(el => {
            const date = el.getAttribute("data-date");
            const archiveInfo = allArchivesList.find(a => a.date === date);
            
            if (!archiveInfo) return;
            
            const match = date.includes(query) || archiveInfo.search_haystack.includes(query);
            if (query === "" || match) {
                el.style.display = "";
            } else {
                el.style.display = "none";
            }
        });
    }

    function filterReportData(query) {
        const matrixRows = document.querySelectorAll("#decision-matrix-table tbody tr");
        matrixRows.forEach(row => {
            const symbol = row.getAttribute("data-symbol") || "";
            if (query === "" || symbol.includes(query)) {
                row.style.display = "";
                if (query !== "") row.classList.add("highlighted");
                else row.classList.remove("highlighted");
            } else {
                row.style.display = "none";
                row.classList.remove("highlighted");
            }
        });

        const stockCards = document.querySelectorAll(".stock-card");
        stockCards.forEach(card => {
            const symbol = card.getAttribute("data-symbol") || "";
            const sector = card.getAttribute("data-sector") || "";
            const industry = card.getAttribute("data-industry") || "";
            const catalystText = card.getAttribute("data-catalyst") || "";
            
            const match = symbol.includes(query) || sector.includes(query) || industry.includes(query) || catalystText.includes(query);
            if (query === "" || match) {
                card.style.display = "";
            } else {
                card.style.display = "none";
            }
        });

        const watchlistRows = document.querySelectorAll("#screened-watchlist-table tbody tr");
        watchlistRows.forEach(row => {
            const symbol = row.getAttribute("data-symbol") || "";
            if (query === "" || symbol.includes(query)) {
                row.style.display = "";
            } else {
                row.style.display = "none";
            }
        });
    }

    function filterKbData(query) {
        const kbRows = document.querySelectorAll("#knowledgebase-data-table tbody tr");
        kbRows.forEach(row => {
            const symbol = row.getAttribute("data-symbol") || "";
            const catalyst = row.getAttribute("data-catalyst") || "";
            const match = symbol.includes(query) || catalyst.includes(query);
            if (query === "" || match) {
                row.style.display = "";
            } else {
                row.style.display = "none";
            }
        });
    }
});
