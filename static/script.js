(function() {
	const prefersLight = window.matchMedia('(prefers-color-scheme: light)').matches;
	const savedTheme = localStorage.getItem('theme');
	document.documentElement.classList.toggle('light', (savedTheme ?? (prefersLight ? 'light' : 'dark')) === 'light');

	const themeBtn = document.getElementById('themeToggle');
	themeBtn.addEventListener('click', () => {
		const isLight = document.documentElement.classList.toggle('light');
		localStorage.setItem('theme', isLight ? 'light' : 'dark');
		themeBtn.textContent = isLight ? '🌞' : '🌙';
	});
	themeBtn.textContent = document.documentElement.classList.contains('light') ? '🌞' : '🌙';

	const menuBtn = document.getElementById('menuBtn');
	const dropdown = document.getElementById('menuDropdown');
	menuBtn.addEventListener('click', () => dropdown.classList.toggle('hidden'));
	document.addEventListener('click', (e) => {
		if (!menuBtn.contains(e.target) && !dropdown.contains(e.target)) dropdown.classList.add('hidden');
	});

	const browseBtn = document.getElementById('browseBtn');
	const outputDir = document.getElementById('outputDir');
	browseBtn.addEventListener('click', async () => {
		setStatus('Opening folder picker...');
		try {
			const res = await fetch('/api/select-folder', { method: 'POST' });
			const data = await res.json();
			if (data && data.path) {
				outputDir.value = data.path;
				setStatus(`Selected: ${data.path}`);
			} else if (data && data.error) {
				setStatus('Error: ' + data.error);
			} else {
				setStatus('No folder selected.');
			}
		} catch (e) {
			setStatus('Error: ' + e.message);
		}
	});

	const urlInput = document.getElementById('urlInput');
	const maxPages = document.getElementById('maxPages');
	const cloneBtn = document.getElementById('cloneBtn');
	const serveBtn = document.getElementById('serveBtn');

	cloneBtn.addEventListener('click', async () => {
		const url = urlInput.value.trim();
		if (!url) { setStatus('Please enter a URL.'); return; }
		setStatus('Cloning... This may take a moment.');
		cloneBtn.disabled = true;
		try {
			const res = await fetch('/api/clone', {
				method: 'POST',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ url, outputDir: outputDir.value.trim(), maxPages: parseInt(maxPages.value, 10) || 200 })
			});
			const data = await res.json();
			if (data.ok) {
				setStatus(`Done. Pages: ${data.pagesCloned}, Assets: ${data.assetsDownloaded}\nSaved to: ${data.savedTo}`);
				serveBtn.disabled = false;
			} else {
				setStatus('Error: ' + (data.error || 'Unknown error'));
			}
		} catch (e) {
			setStatus('Error: ' + e.message);
		} finally {
			cloneBtn.disabled = false;
		}
	});

	serveBtn.addEventListener('click', () => {
		window.open('/serve/', '_blank');
	});

	const helpModal = document.getElementById('helpModal');
	document.getElementById('helpLink').addEventListener('click', (e) => { e.preventDefault(); helpModal.classList.remove('hidden'); });
	document.getElementById('closeHelp').addEventListener('click', () => helpModal.classList.add('hidden'));

	function setStatus(text) {
		document.getElementById('status').textContent = text;
	}
})(); 