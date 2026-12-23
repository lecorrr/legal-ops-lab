# Rspamd marks what it does not trust and does not refuse. People find it in the folder "Junk".
require "fileinto";

if header :is "X-Spam" "Yes" {
    fileinto "Junk";
}
