// Video list management

// Format file size in human-readable format
function formatFileSize(bytes) {
    if (bytes === undefined) return 'Unknown';
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

// Format timestamp for display
function formatTimestamp(timestamp) {
    try {
        const date = new Date(timestamp);
        return date.toLocaleString();
    } catch (e) {
        return timestamp;
    }
}

// Load and display video list
async function loadVideoList() {
    try {
        const response = await fetch('/api/videos');
        const data = await response.json();

        const videoList = document.getElementById('videoList');

        if (data.videos && data.videos.length > 0) {
            videoList.innerHTML = data.videos.map(video => `
                <li class="video-item">
                    <div class="video-item-header">${formatTimestamp(video.timestamp)}</div>
                    <div class="video-item-info">
                        Size: ${formatFileSize(video.size_bytes)}
                        ${video.has_metadata ? '• Has metadata' : ''}
                    </div>
                    <div class="video-item-actions">
                        <button onclick="downloadVideo('${video.timestamp}')">Download</button>
                        <button class="video-delete" title="Delete video" onclick="deleteVideo('${video.timestamp}')">
                            <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                                <polyline points="3 6 5 6 21 6"></polyline>
                                <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"></path>
                                <path d="M10 11v6M14 11v6"></path>
                                <path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"></path>
                            </svg>
                        </button>
                    </div>
                </li>
            `).join('');
        } else {
            videoList.innerHTML = '<li class="video-empty">No videos available</li>';
        }
    } catch (error) {
        console.error('Error loading video list:', error);
        document.getElementById('videoList').innerHTML = '<li class="video-empty">Error loading videos</li>';
    }
}

// Download video as ZIP
function downloadVideo(timestamp) {
    window.location.href = `/api/videos/${timestamp}/download`;
}

// Delete video and its metadata
async function deleteVideo(timestamp) {
    if (!confirm(`Delete video ${formatTimestamp(timestamp)}?`)) return;
    try {
        const response = await fetch(`/api/videos/${encodeURIComponent(timestamp)}`, { method: 'DELETE' });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
    } catch (error) {
        console.error('Error deleting video:', error);
        alert('Failed to delete video');
    }
    loadVideoList();
}

const saveVideo = () => {
  socket.emit("save_video");
};

