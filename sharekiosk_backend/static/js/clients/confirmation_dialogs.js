/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.confirmationDialog = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var confirmationDialog = {

    /**
     * Initialize the modal dialog box that is used to approve / cancel cash instructions and market orders.
     *
     * Primarily consists of event handlers to ensure that repeated clicks of
     * approval / cancellation buttons are ignored so that request is processed only once.
     *
     * @param event - The click event for the button that will open the modal dialog.
     */
    initActionConfirmationModal: function (event) {
      let $modal = $('#' + event.target.id).next('div.modal')
      let $confirmBtn = $modal.find('input[name=confirm]')
      let $form = $modal.find('form')

      $confirmBtn.one('click', function () {
        $form.submit()
        $modal.modal('hide')
      })

      $modal.on('hidden.bs.modal', function () {
        $confirmBtn.off('click')
      })
    },

    initCashInstructionConfirmationModal: function (event) {
      initFromConfirmationModal(event, $(this), getCashInstructionDetails)
    },

    initMarketOrderConfirmationModal: function (event) {
      initFromConfirmationModal(event, $(this), getMarketOrderDetails)
    }
  }

  return confirmationDialog
})); // eslint-disable-line semi

function initFromConfirmationModal (event, $form, detailFunction) {
  event.preventDefault()

  let $modal = $('div.modal')
  let $confirmBtn = $modal.find('input[name=confirm]')
  let $bodyContent = $modal.find('div.modal-body > p')

  $bodyContent.html(detailFunction($modal.data('client')))
  $modal.modal('show')

  $confirmBtn.one('click', function () {
    console.log('!!!')
    $form.off('submit') // Re-enable normal submit event handling
    $modal.modal('hide')
    $('#submit-id-submit').click() // Click button to submit form
  })

  $modal.on('hidden.bs.modal', function () {
    $confirmBtn.off('click')
  })
}

function getCashInstructionDetails (clientName) {
  return 'Please confirm that you want to <span class="text-primary font-weight-bold">submit</span> this ' +
      'instruction for <span class="text-primary font-weight-bold">' + clientName + '</span> to ' +
      '<span class="text-primary font-weight-bold">' + $('#id_instruction_type option:selected').text().toLowerCase() +
      ' R ' + utils.formatAmount($('#id_amount').val()) + '</span>? This action cannot be undone.'
}

function getMarketOrderDetails (clientName) {
  return 'Please confirm that you want to <span class="text-primary font-weight-bold">submit</span> this ' +
      'order for <span class="text-primary font-weight-bold">' + clientName + '</span> to ' +
      '<span class="text-primary font-weight-bold">' + $('#id_side option:selected').text().toLowerCase() +
      ' ' + $('#id_quantity').val() + ' ' + $('#id_security option:selected').text().split('-')[0] + ' @ ' + ' R ' +
      utils.formatAmount($('#id_price').val()) + '</span>? This action cannot be undone.'
}
