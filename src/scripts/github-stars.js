{
  // The navigation bar's GitHub button shows how many stars the app's
  // repository has, asked of GitHub when the page opens. Until the first
  // star, and whenever GitHub doesn't answer, the button stays as written.
  const starCount = document.getElementById('star-count');
  fetch('https://api.github.com/repos/atelier-workspace/atelier-desktop')
    .then((response) => (response.ok ? response.json() : null))
    .then((repository) => {
      const stars = repository?.stargazers_count ?? 0;
      if (stars > 0) starCount.textContent = new Intl.NumberFormat('en-GB', { notation: 'compact' }).format(stars);
    })
    .catch(() => {});
}
