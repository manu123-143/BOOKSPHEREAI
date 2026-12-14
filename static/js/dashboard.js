document.addEventListener("DOMContentLoaded", function () {

    initialiseGreeting();
    initialiseCounters();
    initialiseProgressBar();
    initialiseDashboardCharts();

});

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

    if (currentHour >= 5 && currentHour < 12) {
        greeting = "Good morning";
    } else if (currentHour >= 12 && currentHour < 17) {
        greeting = "Good afternoon";
    } else if (currentHour >= 17 && currentHour < 22) {
        greeting = "Good evening";
    } else {
        greeting = "Welcome back";
    }

    greetingElement.textContent =
        greeting;

}

function initialiseCounters() {

    const counters =
        document.querySelectorAll(".dashboard-counter");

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
                Math.min(elapsed / duration, 1);

            const easedProgress =
                1 - Math.pow(1 - progress, 3);

            counter.textContent =
                Math.floor(targetValue * easedProgress);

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

function initialiseProgressBar() {

    const progressBar =
        document.querySelector(".dashboard-progress-fill");

    if (!progressBar) {
        return;
    }

    const progressValue =
        Math.min(
            Math.max(
                Number(progressBar.dataset.progress) || 0,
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
        document.getElementById("statusChart");

    if (!chartCanvas) {
        return;
    }

    const values = [
        Number(data.reading) || 0,
        Number(data.completed) || 0,
        Number(data.wantToRead) || 0
    ];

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

    const labels =
        Array.isArray(data.genreLabels)
            ? data.genreLabels
            : [];

    const values =
        Array.isArray(data.genreValues)
            ? data.genreValues
            : [];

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

            responsive: true,

            maintainAspectRatio: false,

            animation: {
                duration: 1100
            },

            scales: {

                x: {

                    grid: {
                        display: false
                    },

                    ticks: {
                        color: "#94a3b8",
                        font: {
                            size: 10
                        }
                    }

                },

                y: {

                    beginAtZero: true,

                    ticks: {

                        color: "#94a3b8",

                        precision: 0,

                        stepSize: 1,

                        font: {
                            size: 10
                        }

                    },

                    grid: {
                        color: "rgba(255, 255, 255, 0.05)"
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