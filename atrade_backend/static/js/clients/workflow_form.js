/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.workflow = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var workflow = {

    /**
     * Get the current clickatell account balance.
     */
    getBalance: function () {
      let ajaxCall = $.ajax({
        url: '/clickatell/api/v1/balance/',
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        // Update balance displayed on-screen
        $('#account_balance-spinner').removeClass('spinner')
        $('#account_balance').text('R ' + data.balance.toFixed(2))
        workflow.setWarningLevel(data.balance)
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        messages.error(xhr.status + ': ' + err, false)
      })
    },

    /**
     * Add a visual indicator on-screen if account balance is running low.
     * @param balanceRemaining {float} - The current account balance (e.g. as returned by 'getBalance').
     */
    setWarningLevel: function (balanceRemaining) {
      var warningText = ''
      var warningLevel = ''

      if (balanceRemaining < 50) {
        warningLevel = 'warning'
        warningText = 'Account low!'
      } else if (balanceRemaining < 10) {
        warningLevel = 'danger'
        warningText = 'Account very low!'
      } else {
        // Still fine
        return
      }

      $('#account_balance').append(
        '<span class="ml-1 align-baseline icon icon-warning text-' + warningLevel + '" data-toggle="tooltip" title="' + warningText + '"></span>')
      $('[data-toggle="tooltip"]').tooltip()
    },

    /**
     * Send a one time pin (OTP) to a client.
     * @param clientUUID {string} - The UUID of the client record to send the pin to.
     */
    sendOTP: function (clientUUID) {
      $('#otp_button-spinner').attr('class', 'float-right spinner ml-1')

      let ajaxCall = $.ajax({
        url: '/clickatell/api/v1/otp/' + clientUUID + '/',
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        if (data.errorCode === null) {
          messages.info(data.result)
        } else {
          messages.error(data.result)
        }
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        messages.error(xhr.status + ': ' + err, false)
      })

      ajaxCall.always(function () {
        $('#otp_button-spinner').attr('class', 'd-none')
      })
    }
  }

  return workflow
})); // eslint-disable-line semi
