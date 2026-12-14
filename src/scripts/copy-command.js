{
  // The "Copy" button of the install command. It only shows where the
  // browser can write to the clipboard; elsewhere the command is selected
  // by hand.
  const button = document.getElementById('copy-command');
  const command = document.getElementById('install-command');

  if (navigator.clipboard) {
    button.hidden = false;
    button.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(command.textContent);
        button.textContent = 'Copied';
      } catch {
        button.textContent = 'Not copied';
      }
      setTimeout(() => { button.textContent = 'Copy'; }, 2000);
    });
  }
}
