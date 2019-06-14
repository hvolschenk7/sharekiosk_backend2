/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.statement = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var statement = {

    // Check to see if the generate button should be enabled
    checkGenerateButton: function () {
      const startDate = $('#id_date_min').val()
      const endDate = $('#id_date_max').val()
      const clientUuid = $('#id_client_uuid').val()
      $('#generate-button').attr('disabled', startDate === '' || endDate === '' || clientUuid === '' || clientUuid == null)
    },

    initFields: function (url, token) {
      // Initialize the user interface as soon as the page is ready.
      filteredTable.initUI(url, token, filteredTable.filterRecords)

      $('#div_id_client_uuid').removeClass('d-none')

      $('#filter-button').click(function (e) {
        e.preventDefault()
        filteredTable.updateTable($('#filtered_table'))
      })

      // We need to wait for select2 to initialize before adding change handlers
      setTimeout(() => {
        $('#id_date_min,#id_date_max').change(statement.checkGenerateButton)
        $('.select2').on('DOMSubtreeModified', statement.checkGenerateButton)
      }, 0)

      $('#generate-button').click(async function (e) {
        e.preventDefault()

        let $buttonText = $('#generate-button-text')
        utils.showSpinnerFor($buttonText, 'right')

        const startDate = $('#id_date_min').val()
        const endDate = $('#id_date_max').val()
        const clientUUID = $('#id_client_uuid').val()

        const res = await fetch(`/clients/api/statements/generate/${clientUUID}/${utils.convertDate(startDate)}/${utils.convertDate(endDate)}/`, {
          headers: {
            'Authorization': `Token ${token}`
          }
        })
        const blob = await res.blob()
        const url = URL.createObjectURL(blob)

        // We create a dummy anchor element and click it to download the file
        const a = document.createElement('a')
        a.href = url
        a.download = `statement-${startDate}-${endDate}.pdf`;
        const node = document.body.appendChild(a)
        a.click()

        // And then delete the dummy anchor element
        document.body.removeChild(node)
        utils.hideSpinnerFor($buttonText)
      })
    }
  }

  return statement
})); // eslint-disable-line semi
