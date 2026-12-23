-- The address that people see has to be the one that signed in for sending. Postfix compares
-- only the envelope, so a stolen password would do to write as any colleague.
rspamd_config.SHOWN_SENDER_IS_ANOTHER = {
  callback = function(task)
    if not task:get_user() then
      return
    end

    local shown, envelope = task:get_from('mime') or {}, task:get_from('smtp') or {}

    if #shown ~= 1 or #envelope ~= 1 or shown[1].addr:lower() ~= envelope[1].addr:lower() then
      task:set_pre_result('reject', 'The address in "From" is not the one you signed in for')
    end
  end,
  type = 'prefilter',
}

local function is_in(file, name)
  for line in io.lines(file) do
    if line:match('^%S+') == name then
      return true
    end
  end

  return false
end

-- Postfix asks for the password once, when somebody signs in. Who has left meanwhile and keeps
-- the connection open is stopped here.
rspamd_config.SENDER_HAS_LEFT = {
  callback = function(task)
    local name = (task:get_user() or ''):lower():match('^(.+)@fictio%.test$')

    if name and not is_in('/srv/accounts/list', name) and not is_in('/etc/mail-programs', name) then
      task:set_pre_result('reject', 'This account is closed')
    end
  end,
  type = 'prefilter',
}
