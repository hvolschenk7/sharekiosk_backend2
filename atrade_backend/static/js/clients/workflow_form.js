/* eslint no-undef: "off" */

function getBalance () {
  $.ajax({
    url: '/clickatell/balance/',
    type: 'GET',

    success: function (data) {
      // Update balance displayed on-screen
      $('#account_balance-spinner').removeClass('spinner')
      $('#account_balance').text('R ' + data.balance.toFixed(2))
      setWarningLevel(data.balance)
    },

    error: function (xhr, errmsg, err) {
      messages.error(xhr.status + ': ' + err, false)
    }
  })
}

function setWarningLevel (balanceRemaining) {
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
}

function sendOTP (clientUUID) {
  $('#otp_button-spinner').attr('class', 'float-right spinner ml-1')
  $.ajax({
    url: '/clickatell/otp/' + clientUUID + '/',
    type: 'GET',

    success: function (data) {
      if (data.errorCode === null) {
        messages.info(data.result)
      } else {
        messages.error(data.result)
      }
    },

    error: function (xhr, errmsg, err) {
      messages.error(xhr.status + ': ' + err, false)
    }
  }).then(function () {
    $('#otp_button-spinner').attr('class', 'd-none')
  })
}

$(document).ready(function () {
  getBalance()
})
