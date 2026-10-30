document.addEventListener("DOMContentLoaded", function () {

    initialiseSidebar();
    initialiseGreeting();
    initialiseCounters();
    initialiseProgressBar();
    initialiseDashboardCharts();
    initialiseSearchShortcut();

});


/* =========================================================
   SIDEBAR
   ========================================================= */

function initialiseSidebar() {

    const dashboardLayout =
        document.getElementById("dashboardLayout");

    const sidebar =
        document.getElementById("dashboardSidebar");

    const toggleButton =
        document.getElementById("sidebarToggleBtn");

    const closeButton =
        document.getElementById("sidebarCloseBtn");

    const overlay =
        document.getElementById("sidebarOverlay");

    if (
        !dashboardLayout ||
        !sidebar ||
        !toggleButton
    ) {
        return;
    }

    const desktopBreakpoint = 992;

    const savedSidebarState =
        localStorage.getItem("bookSphereSidebarCollapsed");

    function isMobileView() {

        return window.innerWidth <= desktopBreakpoint;

    }

    function openMobileSidebar() {

        dashboardLayout.classList.add("sidebar-mobile-open");

        document.body.classList.add("sidebar-open");

        toggleButton.setAttribute(
            "aria-expanded",
            "true"
        );

    }

    function closeMobileSidebar() {

        dashboardLayout.classList.remove("sidebar-mobile-open");

        document.body.classList.remove("sidebar-open");

        toggleButton.setAttribute(
            "aria-expanded",
            "false"
        );

    }

    function collapseDesktopSidebar() {

        dashboardLayout.classList.add("sidebar-collapsed");

        localStorage.setItem(
            "bookSphereSidebarCollapsed",
            "true"
        );

        toggleButton.setAttribute(
            "aria-expanded",
            "false"
        );

    }

    function expandDesktopSidebar() {

        dashboardLayout.classList.remove("sidebar-collapsed");

        localStorage.setItem(
            "bookSphereSidebarCollapsed",
            "false"
        );

        toggleButton.setAttribute(
            "aria-expanded",
            "true"
        );

    }

    function restoreSidebarState() {

        if (isMobileView()) {

            dashboardLayout.classList.remove("sidebar-collapsed");

            closeMobileSidebar();

            return;

        }

        dashboardLayout.classList.remove("sidebar-mobile-open");

        document.body.classList.remove("sidebar-open");

        if (savedSidebarState === "true") {

            collapseDesktopSidebar();

        } else {

            expandDesktopSidebar();

        }

    }

    restoreSidebarState();

    toggleButton.addEventListener("click", function () {

        if (isMobileView()) {

            const sidebarIsOpen =
                dashboardLayout.classList.contains(
                    "sidebar-mobile-open"
                );

            if (sidebarIsOpen) {

                closeMobileSidebar();

            } else {

                openMobileSidebar();

            }

            return;

        }

        const sidebarIsCollapsed =
            dashboardLayout.classList.contains(
                "sidebar-collapsed"
            );

        if (sidebarIsCollapsed) {

            expandDesktopSidebar();

        } else {

            collapseDesktopSidebar();

        }

    });

    if (closeButton) {

        closeButton.addEventListener("click", function () {

            closeMobileSidebar();

        });

    }

    if (overlay) {

        overlay.addEventListener("click", function () {

            closeMobileSidebar();

        });

    }

    const sidebarLinks =
        sidebar.querySelectorAll(".sidebar-link");

    sidebarLinks.forEach(function (link) {

        link.addEventListener("click", function () {

            if (isMobileView()) {

                closeMobileSidebar();

            }

        });

    });

    document.addEventListener("keydown", function (event) {

        if (event.key === "Escape") {

            closeMobileSidebar();

        }

    });

    let resizeTimer;

    window.addEventListener("resize", function () {

        clearTimeout(resizeTimer);

        resizeTimer = setTimeout(function () {

            if (isMobileView()) {

                dashboardLayout.classList.remove(
                    "sidebar-collapsed"
                );

                closeMobileSidebar();

            } else {

                dashboardLayout.classList.remove(
                    "sidebar-mobile-open"
                );

                document.body.classList.remove(
                    "sidebar-open"
                );

                const currentSavedState =
                    localStorage.getItem(
                        "bookSphereSidebarCollapsed"
                    );

                if (currentSavedState === "true") {

                    dashboardLayout.classList.add(
                        "sidebar-collapsed"
                    );

                    toggleButton.setAttribute(
                        "aria-expanded",
                        "false"
                    );

                } else {

                    dashboardLayout.classList.remove(
                        "sidebar-collapsed"
                    );

                    toggleButton.setAttribute(
                        "aria-expanded",
                        "true"
                    );

                }

            }

            resizeDashboardCharts();

        }, 180);

    });

}


/* =========================================================
   SEARCH KEYBOARD SHORTCUT
   ========================================================= */

function initialiseSearchShortcut() {

    document.addEventListener("keydown", function (event) {

        const activeElement =
            document.activeElement;

        const isTyping =
            activeElement &&
            (
                activeElement.tagName === "INPUT" ||
                activeElement.tagName === "TEXTAREA" ||
                activeElement.tagName === "SELECT" ||
                activeElement.isContentEditable
            );

        if (isTyping) {
            return;
        }

        if (event.key === "/") {

            const searchLink =
                document.querySelector(
                    ".topbar-search-link"
                );

            if (!searchLink) {
                return;
            }

            event.preventDefault();

            searchLink.click();

        }

    });

}


/* =========================================================
   GREETING
   ========================================================= */

function initialiseGreeting() {

    const greetingElement =
        document.getElementById("dashboardGreeting");

    if (!greetingElement) {
        return;
    }

    const currentHour =
        new Date().getHours();

    let greeting =
        "Welcome back";

    if (
        currentHour >= 5 &&
        currentHour < 12
    ) {

        greeting = "Good morning";

    } else if (
        currentHour >= 12 &&
        currentHour < 17
    ) {

        greeting = "Good afternoon";

    } else if (
        currentHour >= 17 &&
        currentHour < 22
    ) {

        greeting = "Good evening";

    }

    greetingElement.textContent =
        greeting;

}


/* =========================================================
   COUNTERS
   ========================================================= */

function initialiseCounters() {

    const counters =
        document.querySelectorAll(
            ".dashboard-counter"
        );

    counters.forEach(function (counter) {

        const targetValue =
            Number(counter.dataset.count) || 0;

        const duration =
            900;

        const startTime =
            performance.now();

        function updateCounter(currentTime) {

            const elapsed =
                currentTime - startTime;

            const progress =
                Math.min(
                    elapsed / duration,
                    1
                );

            const easedProgress =
                1 - Math.pow(
                    1 - progress,
                    3
                );

            counter.textContent =
                Math.floor(
                    targetValue * easedProgress
                );

            if (progress < 1) {

                requestAnimationFrame(
                    updateCounter
                );

            } else {

                counter.textContent =
                    targetValue;

            }

        }

        requestAnimationFrame(
            updateCounter
        );

    });

}


/* =========================================================
   PROGRESS BAR
   ========================================================= */

function initialiseProgressBar() {

    const progressBar =
        document.querySelector(
            ".dashboard-progress-fill"
        );

    if (!progressBar) {
        return;
    }

    const progressValue =
        Math.min(
            Math.max(
                Number(
                    progressBar.dataset.progress
                ) || 0,
                0
            ),
            100
        );

    requestAnimationFrame(function () {

        setTimeout(function () {

            progressBar.style.width =
                progressValue + "%";

        }, 250);

    });

}


/* =========================================================
   DASHBOARD CHARTS
   ========================================================= */

let statusChartInstance = null;
let genreChartInstance = null;

function initialiseDashboardCharts() {

    if (
        typeof Chart === "undefined" ||
        !window.bookSphereDashboardData
    ) {
        return;
    }

    const dashboardData =
        window.bookSphereDashboardData;

    createStatusChart(
        dashboardData
    );

    createGenreChart(
        dashboardData
    );

}


function createStatusChart(data) {

    const chartCanvas =
        document.getElementById(
            "statusChart"
        );

    if (!chartCanvas) {
        return;
    }

    if (statusChartInstance) {

        statusChartInstance.destroy();

    }

    const values = [
        Number(data.reading) || 0,
        Number(data.completed) || 0,
        Number(data.wantToRead) || 0
    ];

    statusChartInstance =
        new Chart(chartCanvas, {

            type: "doughnut",

            data: {

                labels: [
                    "Reading",
                    "Completed",
                    "Want to Read"
                ],

                datasets: [{

                    data: values,

                    backgroundColor: [
                        "rgba(56, 189, 248, 0.85)",
                        "rgba(34, 197, 94, 0.85)",
                        "rgba(139, 92, 246, 0.85)"
                    ],

                    borderColor: [
                        "rgba(56, 189, 248, 1)",
                        "rgba(34, 197, 94, 1)",
                        "rgba(139, 92, 246, 1)"
                    ],

                    borderWidth: 1,

                    hoverOffset: 8

                }]

            },

            options: {

                responsive: true,

                maintainAspectRatio: false,

                cutout: "68%",

                animation: {
                    duration: 1100
                },

                plugins: {

                    legend: {

                        position: "bottom",

                        labels: {

                            color: "#94a3b8",

                            usePointStyle: true,

                            pointStyle: "circle",

                            padding: 22,

                            font: {
                                size: 11
                            }

                        }

                    },

                    tooltip: {

                        backgroundColor:
                            "rgba(15, 23, 42, 0.96)",

                        titleColor:
                            "#ffffff",

                        bodyColor:
                            "#cbd5e1",

                        borderColor:
                            "rgba(255, 255, 255, 0.1)",

                        borderWidth: 1,

                        padding: 12

                    }

                }

            }

        });

}


function createGenreChart(data) {

    const chartCanvas =
        document.getElementById("genreChart");

    if (!chartCanvas) {
        return;
    }

    if (genreChartInstance) {
        genreChartInstance.destroy();
    }

    const labels =
        Array.isArray(data.genreLabels)
            ? data.genreLabels.slice(0, 6)
            : [];

    const values =
        Array.isArray(data.genreValues)
            ? data.genreValues.slice(0, 6)
            : [];

    genreChartInstance =
        new Chart(chartCanvas, {

            type: "bar",

            data: {

                labels: labels,

                datasets: [{

                    label: "Books",

                    data: values,

                    backgroundColor:
                        "rgba(99, 102, 241, 0.72)",

                    borderColor:
                        "rgba(129, 140, 248, 1)",

                    borderWidth: 1,

                    borderRadius: 8,

                    borderSkipped: false

                }]

            },

            options: {

                indexAxis: "y",

                responsive: true,

                maintainAspectRatio: false,

                animation: {
                    duration: 1100
                },

                scales: {

                    x: {

                        beginAtZero: true,

                        ticks: {

                            color: "#94a3b8",

                            precision: 0,

                            stepSize: 1,

                            font: {
                                size: 11
                            }

                        },

                        grid: {
                            color:
                                "rgba(255, 255, 255, 0.05)"
                        }

                    },

                    y: {

                        ticks: {

                            color: "#94a3b8",

                            autoSkip: false,

                            font: {
                                size: 11
                            },

                            callback: function (value) {

                                const label =
                                    this.getLabelForValue(value);

                                if (label.length > 24) {
                                    return label.substring(0, 24) + "...";
                                }

                                return label;

                            }

                        },

                        grid: {
                            display: false
                        }

                    }

                },

                plugins: {

                    legend: {
                        display: false
                    },

                    tooltip: {

                        backgroundColor:
                            "rgba(15, 23, 42, 0.96)",

                        titleColor:
                            "#ffffff",

                        bodyColor:
                            "#cbd5e1",

                        borderColor:
                            "rgba(255, 255, 255, 0.1)",

                        borderWidth: 1,

                        padding: 12

                    }

                }

            }

        });

}


function resizeDashboardCharts() {

    setTimeout(function () {

        if (statusChartInstance) {

            statusChartInstance.resize();

        }

        if (genreChartInstance) {

            genreChartInstance.resize();

        }

    }, 330);

}