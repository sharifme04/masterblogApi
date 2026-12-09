// Function that runs once the window is fully loaded
window.onload = function() {
    // Attempt to retrieve the API base URL from the local storage
    var savedBaseUrl = localStorage.getItem('apiBaseUrl');
    // If a base URL is found in local storage, load the posts
    if (savedBaseUrl) {
        document.getElementById('api-base-url').value = savedBaseUrl;
        loadPosts();
    }
}

// Show a short status or error message under the forms
function showMessage(text, isError) {
    const message = document.getElementById('message');
    message.textContent = text;
    message.className = isError ? 'message error' : 'message';
}

// Build the URL for the posts, using the search and sort controls
function buildPostsUrl(baseUrl) {
    const searchTerm = document.getElementById('search-term').value.trim();
    const sortField = document.getElementById('sort-field').value;
    const direction = document.getElementById('sort-direction').value;

    // Searching uses /posts/search?q=..., which looks in title, content, author and date
    const path = searchTerm ? '/posts/search' : '/posts';
    const params = new URLSearchParams();
    if (searchTerm) { params.set('q', searchTerm); }
    // The search endpoint returns posts unsorted, so sorting is done below in that case
    if (sortField && !searchTerm) {
        params.set('sort', sortField);
        params.set('direction', direction);
    }
    const query = params.toString();
    return baseUrl + path + (query ? '?' + query : '');
}

// Sort posts in the browser (used for search results)
function sortPosts(posts, field, direction) {
    const factor = direction === 'desc' ? -1 : 1;
    return posts.slice().sort((a, b) => {
        const left = String(a[field] || '').toLowerCase();
        const right = String(b[field] || '').toLowerCase();
        // YYYY-MM-DD strings sort correctly as text, and so do the other fields
        return left < right ? -factor : left > right ? factor : 0;
    });
}

// Function to fetch all the posts from the API and display them on the page
function loadPosts() {
    // Retrieve the base URL from the input field and save it to local storage
    var baseUrl = document.getElementById('api-base-url').value;
    localStorage.setItem('apiBaseUrl', baseUrl);

    // Use the Fetch API to send a GET request to the posts endpoint
    fetch(buildPostsUrl(baseUrl))
        .then(response => response.json().then(data => ({ ok: response.ok, data: data })))
        .then(result => {
            if (!result.ok) {
                showMessage(result.data.error || 'Could not load posts.', true);
                return;
            }
            showMessage('', false);

            var posts = result.data;
            const sortField = document.getElementById('sort-field').value;
            if (sortField && document.getElementById('search-term').value.trim()) {
                posts = sortPosts(posts, sortField, document.getElementById('sort-direction').value);
            }

            // Clear out the post container first
            const postContainer = document.getElementById('post-container');
            postContainer.innerHTML = '';

            if (posts.length === 0) {
                showMessage('No posts found.', false);
            }

            // For each post in the response, create a new post element and add it to the page.
            // textContent is used (not innerHTML) so post text can never run as HTML or script.
            posts.forEach(post => {
                const postDiv = document.createElement('div');
                postDiv.className = 'post';

                const title = document.createElement('h2');
                title.textContent = post.title;

                const meta = document.createElement('p');
                meta.className = 'meta';
                meta.textContent = 'by ' + (post.author || 'Unknown') + (post.date ? ' · ' + post.date : '');

                const content = document.createElement('p');
                content.textContent = post.content;

                const deleteButton = document.createElement('button');
                deleteButton.textContent = 'Delete';
                deleteButton.addEventListener('click', () => deletePost(post.id));

                postDiv.append(title, meta, content, deleteButton);
                postContainer.appendChild(postDiv);
            });
        })
        .catch(error => {
            console.error('Error:', error);
            showMessage('Could not reach the API. Check the base URL and that the backend is running.', true);
        });
}

// Function to send a POST request to the API to add a new post
function addPost() {
    // Retrieve the values from the input fields
    var baseUrl = document.getElementById('api-base-url').value;
    var postTitle = document.getElementById('post-title').value;
    var postContent = document.getElementById('post-content').value;
    var postAuthor = document.getElementById('post-author').value.trim();
    var postDate = document.getElementById('post-date').value;

    // Author and date are optional; the API fills in defaults when they are left out
    const newPost = { title: postTitle, content: postContent };
    if (postAuthor) { newPost.author = postAuthor; }
    if (postDate) { newPost.date = postDate; }

    // Use the Fetch API to send a POST request to the /posts endpoint
    fetch(baseUrl + '/posts', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(newPost)
    })
    .then(response => response.json().then(data => ({ ok: response.ok, data: data })))
    .then(result => {
        if (!result.ok) {
            const fields = result.data.missing_fields || result.data.invalid_fields;
            showMessage((result.data.error || 'Could not add the post.') + (fields ? ' (' + fields.join(', ') + ')' : ''), true);
            return;
        }
        console.log('Post added:', result.data);
        ['post-title', 'post-content', 'post-author', 'post-date'].forEach(id => {
            document.getElementById(id).value = '';
        });
        loadPosts(); // Reload the posts after adding a new one
    })
    .catch(error => {
        console.error('Error:', error);
        showMessage('Could not reach the API. Check the base URL and that the backend is running.', true);
    });
}

// Function to send a DELETE request to the API to delete a post
function deletePost(postId) {
    var baseUrl = document.getElementById('api-base-url').value;

    // Use the Fetch API to send a DELETE request to the specific post's endpoint
    fetch(baseUrl + '/posts/' + postId, {
        method: 'DELETE'
    })
    .then(response => {
        console.log('Post deleted:', postId);
        loadPosts(); // Reload the posts after deleting one
    })
    .catch(error => console.error('Error:', error));  // If an error occurs, log it to the console
}
