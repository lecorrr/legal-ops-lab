# Postfix hands every message to this socket and waits for the answer.
bind_socket = "/run/mail/filter mode=0660 owner=_rspamd group=postfix";
milter = yes;
timeout = 60s;
upstream "local" {
  default = yes;
  self_scan = yes;
}
