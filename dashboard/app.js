// Global Variables for Data and Chart Instances
let rawData = null;
let filteredData = [];
let chartInstances = {};

// Palette Colors matching style.css variables
const colors = {
    blue: '#3b82f6',
    cyan: '#06b6d4',
    indigo: '#6366f1',
    violet: '#8b5cf6',
    success: '#10b981',
    warning: '#f59e0b',
    danger: '#ef4444',
    gridColor: 'rgba(255, 255, 255, 0.05)',
    textColor: '#94a3b8'
};

// Document Ready
document.addEventListener('DOMContentLoaded', () => {
    loadData();
    setupEventListeners();
});

// Load JSON data
function loadData() {
    fetch('data.json')
        .then(response => {
            if (!response.ok) {
                throw new Error("HTTP error " + response.status);
            }
            return response.json();
        })
        .then(json => {
            rawData = json;
            filteredData = json.transactions;
            
            // Populate slicers with options
            populateSlicers();
            
            // Render dashboard widgets
            updateDashboard();
            
            // Hide loading overlay
            const loader = document.getElementById('loading-overlay');
            if (loader) {
                loader.classList.add('hidden');
            }
        })
        .catch(err => {
            console.error("Failed to load dashboard data:", err);
            document.querySelector('.loading-text').innerText = "Error loading data. Please ensure you ran 'src/analytics.py'.";
        });
}

// Setup Event Listeners for Filters
function setupEventListeners() {
    document.getElementById('store-slicer').addEventListener('change', filterData);
    document.getElementById('category-slicer').addEventListener('change', filterData);
    document.getElementById('brand-slicer').addEventListener('change', filterData);
    
    document.getElementById('reset-filters').addEventListener('click', () => {
        document.getElementById('store-slicer').value = 'all';
        document.getElementById('category-slicer').value = 'all';
        document.getElementById('brand-slicer').value = 'all';
        filterData();
    });
}

// Populate Slicers (Dropdown Select Inputs)
function populateSlicers() {
    const storeSlicer = document.getElementById('store-slicer');
    const categorySlicer = document.getElementById('category-slicer');
    const brandSlicer = document.getElementById('brand-slicer');
    
    // Get unique values from transactions
    const stores = [...new Set(rawData.transactions.map(item => item.store_name))].sort();
    const categories = [...new Set(rawData.transactions.map(item => item.category_name))].sort();
    const brands = [...new Set(rawData.transactions.map(item => item.brand_name))].sort();
    
    // Populate Stores
    stores.forEach(store => {
        const opt = document.createElement('option');
        opt.value = store;
        opt.textContent = store;
        storeSlicer.appendChild(opt);
    });
    
    // Populate Categories
    categories.forEach(cat => {
        const opt = document.createElement('option');
        opt.value = cat;
        opt.textContent = cat;
        categorySlicer.appendChild(opt);
    });
    
    // Populate Brands
    brands.forEach(brand => {
        const opt = document.createElement('option');
        opt.value = brand;
        opt.textContent = brand;
        brandSlicer.appendChild(opt);
    });
}

// Filter dataset dynamically on the client-side
function filterData() {
    const selectedStore = document.getElementById('store-slicer').value;
    const selectedCategory = document.getElementById('category-slicer').value;
    const selectedBrand = document.getElementById('brand-slicer').value;
    
    filteredData = rawData.transactions.filter(item => {
        const storeMatch = (selectedStore === 'all' || item.store_name === selectedStore);
        const categoryMatch = (selectedCategory === 'all' || item.category_name === selectedCategory);
        const brandMatch = (selectedBrand === 'all' || item.brand_name === selectedBrand);
        return storeMatch && categoryMatch && brandMatch;
    });
    
    updateDashboard();
}

// Main update orchestrator
function updateDashboard() {
    calculateKPIs();
    renderSalesTrend();
    renderCustomerSegments();
    renderCategorySales();
    renderBrandSales();
    renderStaffPerformance();
    renderDemographicsTable();
    renderStockInventory();
    renderShippingStatus();
}

// Format Currency
function formatCurrency(value) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD',
        minimumFractionDigits: 2,
        maximumFractionDigits: 2
    }).format(value);
}

// 1. Calculate & Populate KPI Cards
function calculateKPIs() {
    // A. Revenue
    const totalRevenue = filteredData.reduce((sum, item) => sum + item.revenue, 0);
    document.getElementById('kpi-revenue').textContent = formatCurrency(totalRevenue);
    
    // B. Orders Count (unique order_id)
    const uniqueOrders = new Set(filteredData.map(item => item.order_id));
    const totalOrders = uniqueOrders.size;
    document.getElementById('kpi-orders').textContent = totalOrders.toLocaleString();
    
    // C. Customers Count (unique customer_id)
    const uniqueCustomers = new Set(filteredData.map(item => item.customer_id));
    const totalCustomers = uniqueCustomers.size;
    document.getElementById('kpi-customers').textContent = totalCustomers.toLocaleString();
    
    // D. Average Order Value (AOV)
    const aov = totalOrders > 0 ? totalRevenue / totalOrders : 0;
    document.getElementById('kpi-aov').textContent = formatCurrency(aov);
    
    // E. Logistics (shipping delays)
    // Find unique orders with their shipping status and delay days
    const uniqueOrderDetails = [];
    const seenOrders = new Set();
    
    filteredData.forEach(item => {
        if (!seenOrders.has(item.order_id)) {
            seenOrders.add(item.order_id);
            uniqueOrderDetails.push({
                order_id: item.order_id,
                shipping_status: item.shipping_status,
                days_delay: item.days_delay
            });
        }
    });
    
    const shippedOrders = uniqueOrderDetails.filter(o => o.shipping_status !== 'Pending');
    const delayedOrders = shippedOrders.filter(o => o.shipping_status === 'Delayed');
    
    const delayPct = shippedOrders.length > 0 ? (delayedOrders.length / shippedOrders.length) * 100 : 0.0;
    document.getElementById('kpi-delay-pct').textContent = delayPct.toFixed(1) + "%";
    
    const validDelays = delayedOrders.map(o => o.days_delay).filter(d => d !== null && d !== undefined);
    const avgDelay = validDelays.length > 0 ? validDelays.reduce((s, v) => s + v, 0) / validDelays.length : 0.0;
    
    document.getElementById('kpi-delay-subtext').innerHTML = `Avg. delay: <span>${avgDelay.toFixed(1)} days</span> (${delayedOrders.length} orders)`;
}

// Helper to destroy existing chart instances
function destroyChart(chartId) {
    if (chartInstances[chartId]) {
        chartInstances[chartId].destroy();
        delete chartInstances[chartId];
    }
}

// 2. Render Time-Series Chart (Monthly Sales & Orders)
function renderSalesTrend() {
    const chartId = 'salesTrendChart';
    destroyChart(chartId);
    
    // Aggregate data by month
    const monthlyData = {};
    filteredData.forEach(item => {
        const month = item.month;
        if (!monthlyData[month]) {
            monthlyData[month] = { revenue: 0, orders: new Set() };
        }
        monthlyData[month].revenue += item.revenue;
        monthlyData[month].orders.add(item.order_id);
    });
    
    const sortedMonths = Object.keys(monthlyData).sort();
    const revenues = sortedMonths.map(m => monthlyData[m].revenue.toFixed(2));
    const ordersCount = sortedMonths.map(m => monthlyData[m].orders.size);
    
    const ctx = document.getElementById(chartId).getContext('2d');
    chartInstances[chartId] = new Chart(ctx, {
        type: 'line',
        data: {
            labels: sortedMonths,
            datasets: [
                {
                    label: 'Net Revenue ($)',
                    data: revenues,
                    borderColor: colors.cyan,
                    backgroundColor: 'rgba(6, 182, 212, 0.05)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.3,
                    yAxisID: 'y'
                },
                {
                    label: 'Orders Count',
                    data: ordersCount,
                    type: 'bar',
                    backgroundColor: 'rgba(99, 102, 241, 0.3)',
                    borderColor: colors.indigo,
                    borderWidth: 1,
                    yAxisID: 'y1'
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { labels: { color: colors.textColor } }
            },
            scales: {
                x: {
                    grid: { color: colors.gridColor },
                    ticks: { color: colors.textColor }
                },
                y: {
                    type: 'linear',
                    display: true,
                    position: 'left',
                    grid: { color: colors.gridColor },
                    ticks: { color: colors.textColor }
                },
                y1: {
                    type: 'linear',
                    display: true,
                    position: 'right',
                    grid: { drawOnChartArea: false },
                    ticks: { color: colors.textColor }
                }
            }
        }
    });
}

// 3. Render Customer Segments Chart (RFM ML Clusters)
function renderCustomerSegments() {
    const chartId = 'customerSegmentsChart';
    destroyChart(chartId);
    
    // Count unique customer IDs by segment
    const segmentCounts = {};
    const uniqueCust = new Set();
    
    filteredData.forEach(item => {
        const custId = item.customer_id;
        const segment = item.customer_segment || "Uncategorized";
        if (!uniqueCust.has(custId)) {
            uniqueCust.add(custId);
            segmentCounts[segment] = (segmentCounts[segment] || 0) + 1;
        }
    });
    
    const labels = Object.keys(segmentCounts);
    const data = Object.values(segmentCounts);
    
    // Update Segments Details Table (Static profiles display count)
    const segmentElements = {
        "Champions": "seg-champions-count",
        "Loyal Customers": "seg-loyal-count",
        "New Customers": "seg-new-count",
        "At Risk / Lost": "seg-risk-count"
    };
    
    // Reset Counts first
    Object.values(segmentElements).forEach(id => {
        document.getElementById(id).textContent = "0";
    });
    
    // Populate details table count dynamically based on filters
    labels.forEach((segment, idx) => {
        const cellId = segmentElements[segment];
        if (cellId) {
            document.getElementById(cellId).textContent = data[idx].toLocaleString();
        }
    });
    
    // Fill up static RFM values from database summary
    rawData.customer_segments.forEach(seg => {
        const prefix = seg.segment === "Champions" ? "champions" :
                       seg.segment === "Loyal Customers" ? "loyal" :
                       seg.segment === "New Customers" ? "new" : "risk";
        
        document.getElementById(`seg-${prefix}-rec`).textContent = seg.avg_recency.toFixed(1) + " days";
        document.getElementById(`seg-${prefix}-freq`).textContent = seg.avg_frequency.toFixed(1) + " orders";
        document.getElementById(`seg-${prefix}-mon`).textContent = formatCurrency(seg.avg_monetary);
    });
    
    const ctx = document.getElementById(chartId).getContext('2d');
    chartInstances[chartId] = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: [colors.violet, colors.blue, colors.success, colors.danger],
                borderColor: '#101623',
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'bottom', labels: { color: colors.textColor } }
            }
        }
    });
}

// 4. Render Sales by Category Chart
function renderCategorySales() {
    const chartId = 'categorySalesChart';
    destroyChart(chartId);
    
    const catSales = {};
    filteredData.forEach(item => {
        const cat = item.category_name;
        catSales[cat] = (catSales[cat] || 0) + item.revenue;
    });
    
    // Sort descending
    const sorted = Object.entries(catSales).sort((a,b) => b[1] - a[1]);
    const labels = sorted.map(x => x[0]);
    const data = sorted.map(x => x[1].toFixed(2));
    
    const ctx = document.getElementById(chartId).getContext('2d');
    chartInstances[chartId] = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Revenue ($)',
                data: data,
                backgroundColor: colors.blue,
                borderColor: colors.blue,
                borderWidth: 1,
                borderRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { color: colors.textColor, font: { size: 9 } }
                },
                y: {
                    grid: { color: colors.gridColor },
                    ticks: { color: colors.textColor }
                }
            }
        }
    });
}

// 5. Render Sales by Brand Chart
function renderBrandSales() {
    const chartId = 'brandSalesChart';
    destroyChart(chartId);
    
    const brandSales = {};
    filteredData.forEach(item => {
        const brand = item.brand_name;
        brandSales[brand] = (brandSales[brand] || 0) + item.revenue;
    });
    
    // Sort descending
    const sorted = Object.entries(brandSales).sort((a,b) => b[1] - a[1]);
    const labels = sorted.map(x => x[0]);
    const data = sorted.map(x => x[1].toFixed(2));
    
    const ctx = document.getElementById(chartId).getContext('2d');
    chartInstances[chartId] = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Revenue ($)',
                data: data,
                backgroundColor: colors.cyan,
                borderColor: colors.cyan,
                borderWidth: 1,
                borderRadius: 6
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { color: colors.textColor }
                },
                y: {
                    grid: { color: colors.gridColor },
                    ticks: { color: colors.textColor }
                }
            }
        }
    });
}

// 6. Render Staff Performance Rankings
function renderStaffPerformance() {
    const chartId = 'staffPerformanceChart';
    destroyChart(chartId);
    
    const staffSales = {};
    filteredData.forEach(item => {
        const rep = item.staff_name;
        staffSales[rep] = (staffSales[rep] || 0) + item.revenue;
    });
    
    const sorted = Object.entries(staffSales).sort((a,b) => a[1] - b[1]); // Ascending for horizontal bars
    const labels = sorted.map(x => x[0]);
    const data = sorted.map(x => x[1].toFixed(2));
    
    const ctx = document.getElementById(chartId).getContext('2d');
    chartInstances[chartId] = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: 'Revenue ($)',
                data: data,
                backgroundColor: colors.violet,
                borderColor: colors.violet,
                borderWidth: 1,
                borderRadius: 6
            }]
        },
        options: {
            indexAxis: 'y',
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { display: false }
            },
            scales: {
                x: {
                    grid: { color: colors.gridColor },
                    ticks: { color: colors.textColor }
                },
                y: {
                    grid: { display: false },
                    ticks: { color: colors.textColor }
                }
            }
        }
    });
}

// 7. Render Geographic Demographics Table
function renderDemographicsTable() {
    const tableBody = document.querySelector('#demographics-table tbody');
    tableBody.innerHTML = '';
    
    // Group dynamically
    const geoGroups = {};
    filteredData.forEach(item => {
        const key = item.customer_state + "||" + item.customer_city;
        if (!geoGroups[key]) {
            geoGroups[key] = {
                state: item.customer_state,
                city: item.customer_city,
                customers: new Set(),
                orders: new Set(),
                revenue: 0
            };
        }
        geoGroups[key].customers.add(item.customer_id);
        geoGroups[key].orders.add(item.order_id);
        geoGroups[key].revenue += item.revenue;
    });
    
    const sortedGeo = Object.values(geoGroups)
        .sort((a,b) => b.revenue - a.revenue)
        .slice(0, 7); // Display top 7 cities
        
    sortedGeo.forEach(geo => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td><strong>${geo.state}</strong></td>
            <td>${geo.city}</td>
            <td class="text-center">${geo.customers.size.toLocaleString()}</td>
            <td class="text-center">${geo.orders.size.toLocaleString()}</td>
            <td class="text-right"><strong>${formatCurrency(geo.revenue)}</strong></td>
        `;
        tableBody.appendChild(tr);
    });
}

// 8. Render Stock Levels by Store (Filtered dynamically by store/category)
function renderStockInventory() {
    const chartId = 'stockInventoryChart';
    destroyChart(chartId);
    
    const selectedStore = document.getElementById('store-slicer').value;
    const selectedCategory = document.getElementById('category-slicer').value;
    
    // Filter stocks dataset
    let filteredStocks = rawData.stock_by_store_category;
    if (selectedStore !== 'all') {
        filteredStocks = filteredStocks.filter(s => s.store_name === selectedStore);
    }
    if (selectedCategory !== 'all') {
        filteredStocks = filteredStocks.filter(s => s.category_name === selectedCategory);
    }
    
    // Group and prepare datasets
    const stores = [...new Set(filteredStocks.map(s => s.store_name))].sort();
    const categories = [...new Set(filteredStocks.map(s => s.category_name))].sort();
    
    // Create mapping of [store][category] -> quantity
    const stockMap = {};
    filteredStocks.forEach(s => {
        if (!stockMap[s.store_name]) stockMap[s.store_name] = {};
        stockMap[s.store_name][s.category_name] = s.stock_quantity;
    });
    
    const datasets = stores.map((store, idx) => {
        const data = categories.map(cat => (stockMap[store] && stockMap[store][cat]) || 0);
        // Colors mapping: Santa Cruz (Cyan), Baldwin (Blue), Rowlett (Indigo)
        const colVal = idx === 0 ? colors.cyan : idx === 1 ? colors.blue : colors.indigo;
        return {
            label: store,
            data: data,
            backgroundColor: colVal,
            borderRadius: 4
        };
    });
    
    const ctx = document.getElementById(chartId).getContext('2d');
    chartInstances[chartId] = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: categories,
            datasets: datasets
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'bottom', labels: { color: colors.textColor } }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { color: colors.textColor, font: { size: 9 } }
                },
                y: {
                    grid: { color: colors.gridColor },
                    ticks: { color: colors.textColor }
                }
            }
        }
    });
}

// 9. Render Shipping Status Donut Chart
function renderShippingStatus() {
    const chartId = 'shippingStatusChart';
    destroyChart(chartId);
    
    // Group statuses on unique orders
    const seenOrders = new Set();
    const statuses = {};
    
    filteredData.forEach(item => {
        if (!seenOrders.has(item.order_id)) {
            seenOrders.add(item.order_id);
            const status = item.shipping_status;
            statuses[status] = (statuses[status] || 0) + 1;
        }
    });
    
    const labels = Object.keys(statuses);
    const data = Object.values(statuses);
    
    // Match colors dynamically based on status name
    const bgColors = labels.map(label => {
        if (label === 'On Time') return colors.success;
        if (label === 'Delayed') return colors.danger;
        return colors.warning; // Pending
    });
    
    const ctx = document.getElementById(chartId).getContext('2d');
    chartInstances[chartId] = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: bgColors,
                borderColor: '#101623',
                borderWidth: 2
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                legend: { position: 'bottom', labels: { color: colors.textColor } }
            }
        }
    });
}
