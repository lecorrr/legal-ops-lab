# In the lab the senders outside the firm have private addresses as well. Rspamd trusts those and
# checks nothing, unless told otherwise. In local.d this line would only add to its own list.
local_addrs = ["127.0.0.0/8"];
