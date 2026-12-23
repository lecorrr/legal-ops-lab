# Version 3 came out in December 2026. Version 2 gets security fixes until December 2027, which
# leaves the new one a year to settle.
FROM n8nio/n8n:2.50.16

COPY flows /srv/flows
COPY apply.mjs /srv/

ENV GENERIC_TIMEZONE=Europe/Kyiv \
    TZ=Europe/Kyiv \
    NODE_EXTRA_CA_CERTS=/run/secrets/ca.crt \
    N8N_LISTEN_ADDRESS=0.0.0.0 \
    # apply.mjs writes these files.
    N8N_ENCRYPTION_KEY_FILE=/tmp/key \
    N8N_INSTANCE_OWNER_PASSWORD_HASH_FILE=/tmp/owner \
    N8N_RUNNERS_AUTH_TOKEN_FILE=/tmp/runners \
    # The one account. Its password is in secrets/automation_password.
    N8N_INSTANCE_OWNER_MANAGED_BY_ENV=true \
    N8N_INSTANCE_OWNER_FIRST_NAME=Fictio \
    N8N_INSTANCE_OWNER_LAST_NAME=IT \
    # The flows read addresses from the environment. Secrets are only in files.
    N8N_BLOCK_ENV_ACCESS_IN_NODE=false \
    # What goes well is not kept: the runs of the bot have people's names in them.
    EXECUTIONS_DATA_SAVE_ON_SUCCESS=none \
    EXECUTIONS_DATA_SAVE_MANUAL_EXECUTIONS=false \
    EXECUTIONS_DATA_MAX_AGE=336 \
    # Nobody here writes programs, so whoever gets into the editor cannot either. n8n would run
    # them apart, in a process that somebody else starts and that nobody does.
    N8N_RUNNERS_MODE=external \
    NODES_EXCLUDE='["n8n-nodes-base.code","n8n-nodes-base.executeCommand","n8n-nodes-base.executeWorkflow","n8n-nodes-base.git","n8n-nodes-base.localFileTrigger","n8n-nodes-base.readWriteFile","n8n-nodes-base.ssh"]' \
    N8N_COMMUNITY_PACKAGES_ENABLED=false \
    N8N_PUBLIC_API_DISABLED=true \
    # No calls home, and none of the AI parts, which nobody here uses.
    N8N_DISABLED_MODULES=agent-evals,agents,chat-hub,instance-ai,knowledge,mcp,mcp-discovery,mcp-registry,skills \
    N8N_DIAGNOSTICS_ENABLED=false \
    N8N_VERSION_NOTIFICATIONS_ENABLED=false \
    N8N_TEMPLATES_ENABLED=false \
    N8N_PERSONALIZATION_ENABLED=false

# Links in messages go without the port when it is the usual one.
ENTRYPOINT ["tini", "--", "sh", "-c", "export CRM_URL=${CRM_URL%:443} WEBSITE_URL=${WEBSITE_URL%:443}; node /srv/apply.mjs && exec /docker-entrypoint.sh"]
