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
      let $modal = $(this)
      let $button = $('#' + event.relatedTarget.id)


      if ($button.data('record-action-type') === 'cash') {
        confirmationDialog.renderCashInstructionDetails(
          $modal,
          $button.text(),
          $button.data('record-client-name'),
          $button.data('record-type'),
          $button.data('record-amount')
        )
      } else if ($button.data('record-action-type') === 'prelist') {
        confirmationDialog.renderCashInstructionDetails(
          $modal,
          $button.text(),
          $button.data('record-client-name'),
          $button.data('record-type'),
          $button.data('record-amount')
        )
      } else {
        confirmationDialog.renderMarketOrderDetails(
          $modal,
          $button.text(),
          $button.data('record-client-name'),
          $button.data('record-side'),
          $button.data('record-quantity'),
          $button.data('record-symbol'),
          $button.data('record-price'),
          $button.data('record-quantity-remaining')
        )
      }

      confirmationDialog.renderModalActions(
        $modal,
        $button.data('record-id'),
        $button.data('record-action-url'),
        $button.data('back-url')
      )

      let $confirmBtn = $modal.find('input[name=confirm]')
      let $form = $modal.find('form')

      // The 'one' binding ensures that the form can only be submitted once
      $confirmBtn.one('click', function () {
        $form.submit()
        $modal.modal('hide')
      })

      $modal.on('hidden.bs.modal', function () {
        // Reset button click binding to default when the modal closes
        $confirmBtn.off('click')
      })
    },

    /**
     * Initialize the modal dialog box that is used to confirm submissions of cash instructions and market orders.
     *
     * Primarily consists of event handlers to ensure that repeated clicks of
     * approval / cancellation buttons are ignored so that request is processed only once.
     *
     * @param event - The click event for the button that will open the modal dialog.
     */
    initSubmitConfirmationModal: function (event) {
      let $form = $(this)

      if ($form.data('hasBeenSubmitted') === true) {
        return false // Don't allow form to be submitted more than once
      }

      event.preventDefault() // Interrupt form submission
      let $modal = $('#confirm-submit')

      if ($modal.data('record-action-type') === 'cash') {
        confirmationDialog.renderCashInstructionDetails(
          $modal,
          'Submit',
          $modal.data('record-client-name'),
          $('#id_instruction_type option:selected').text().toLowerCase(),
          utils.formatAmount($('#id_amount').val())
        )
      } else {
        confirmationDialog.renderMarketOrderDetails(
          $modal,
          'Create',
          $modal.data('record-client-name'),
          $('#id_side option:selected').text().toLowerCase(),
          $('#id_quantity').val(),
          $('#id_security option:selected').text().split('-')[0],
          utils.formatAmount($('#id_price').val())
        )
      }

      let $confirmBtn = $modal.find('input[name=confirm]')

      $confirmBtn.one('click', function () {
        $form.off('submit') // Re-enable normal form submit event handling
        $form.data('hasBeenSubmitted', true) // Flag the form as submitted
        $modal.modal('hide')

        $('#submit-id-submit').click() // Click button again to submit form
        $form.on('submit', confirmationDialog.initSubmitConfirmationModal) // Re-set from submission interrupt
      })

      $modal.on('hidden.bs.modal', function () {
        // Reset button click binding to default when the modal closes
        $confirmBtn.off('click')
      })

      $modal.modal('show')
    },

    /**
     * Render cash instruction details inside of the modal using the data provided.
     *
     * @param $modal - the jQuery model instance (div)
     * @param action - the action to perform (usually 'Approve' or 'Cancel'). Used in modal title.
     * @param clientName - the name of the Client that this instruction relates to
     * @param type - the type of instruction (usually 'deposit' or 'withdraw').
     * @param amount - the amount that this instruction is for.
     */
    renderCashInstructionDetails: function ($modal, action, clientName, type, amount) {
      $modal.find('.modal-title').text(action + ' cash instruction')

      let $bodyContent = $modal.find('div.modal-body > p')

      $bodyContent.html(
        'Please confirm that you want to <span class="text-primary font-weight-bold">' + action.toLowerCase() +
        '</span> this ' + 'instruction for <span class="text-primary font-weight-bold">' + clientName + '</span> to ' +
        '<span class="text-primary font-weight-bold">' + type +
        ' R ' + amount + '</span>? This action cannot be undone.'
      )
    },

    /**
     * Render market order details inside of the modal using the data provided.
     *
     * @param $modal - the jQuery model instance (div)
     * @param action - the action to perform (usually 'Approve' or 'Cancel'). Used in modal title.
     * @param clientName - the name of the Client that this instruction relates to
     * @param side - the side that the order is on (usually 'buy' or 'sell').
     * @param quantity - the number of shares that the order is for.
     * @param symbol - the share's symbol.
     * @param price - the price per share for this order.
     */
    renderMarketOrderDetails: function ($modal, action, clientName, side, quantity, symbol, price, quantityRemaining) {
      $modal.find('.modal-title').text(action + ' market order')

      let $bodyContent = $modal.find('div.modal-body > p')
      let remainingText = typeof quantityRemaining === 'undefined' ? '' : ' ' + quantityRemaining +
        ' shares have not been filled yet.'

      $bodyContent.html(
        'Please confirm that you want to <span class="text-primary font-weight-bold">' + action.toLowerCase() +
        '</span> this order for <span class="text-primary font-weight-bold">' + clientName + '</span> to ' +
        '<span class="text-primary font-weight-bold">' + side + ' ' + quantity + ' ' + symbol + ' @ ' + ' R ' +
        price + '</span>?' + remainingText + ' This action cannot be undone.'
      )
    },

    /**
     * Dynamically renders the action buttons at the bottom of the modal.
     *
     * @param $modal - the jQuery modal instance (div)
     * @param recordID - the database ID of the instruction to be actioned.
     * @param actionURL - the URL to post in order to process this action on the backend.
     * @param backURL - URL to use for the 'Back' button.
     */
    renderModalActions: function ($modal, recordID, actionURL, backURL) {
      let html = '<button type="button" class="btn btn-secondary modal-action" data-dismiss="modal">No</button>' +
        '<form id="id-modal-action-' + recordID + '" action="' + actionURL + '" method="post">' +
        '<input type="hidden" name="csrfmiddlewaretoken" value="' + csrftoken + '">'

      if (typeof backURL !== 'undefined') {
        html += '<input type="hidden" name="back_url" value="' + backURL + '">'
      }

      html += '<input id="submit-cancel-' + recordID + '" name="confirm" value="Yes" ' +
        'class="btn btn-danger modal-action"></form>'
      $modal.find('.modal-actions').html(html)
    }
  }

  return confirmationDialog
})); // eslint-disable-line semi
