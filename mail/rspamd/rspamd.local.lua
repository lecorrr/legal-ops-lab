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
