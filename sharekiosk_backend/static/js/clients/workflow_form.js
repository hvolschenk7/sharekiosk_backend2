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
      let $accountBalance = $('#account_balance')
      utils.showSpinnerFor($accountBalance, 'right')

      let ajaxCall = $.ajax({
        url: '/clickatell/api/v1/balance/',
        type: 'GET'
      })

      ajaxCall.done(function (result) {
        // Update balance displayed on-screen
        utils.hideSpinnerFor($accountBalance)

        $accountBalance.text('R ' + result.data.balance.toFixed(2))
        workflow.setWarningLevel(result.data.balance)
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        messages.error('Error getting Clickatell balance - ' + xhr.status + ': ' + err, false)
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
      let $buttonText = $('#otp_button-text')
      utils.showSpinnerFor($buttonText, 'right')

      let ajaxCall = $.ajax({
        url: '/clickatell/api/v1/otp/' + clientUUID + '/',
        type: 'GET'
      })

      ajaxCall.done(function (result) {
        if (result.success) {
          messages.info(result.message)
        } else {
          messages.error(result.message)
        }
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        messages.error('Error sending one-time-pin - ' + xhr.status + ': ' + err, false)
      })

      ajaxCall.always(function () {
        utils.hideSpinnerFor($buttonText)
      })
    }
  }

  return workflow
})); // eslint-disable-line semi
