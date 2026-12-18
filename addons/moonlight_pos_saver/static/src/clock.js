function refreshClock() {
    const now = new Date();
    document.querySelector("time").textContent = now.toLocaleTimeString("en-GB", {hour:"2-digit",minute:"2-digit"});
    document.querySelector("span").textContent = now.toLocaleDateString("en-GB", {weekday:"long", day:"numeric", month:"long"});
}
refreshClock();
setInterval(refreshClock, 10000);
