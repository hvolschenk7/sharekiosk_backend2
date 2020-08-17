/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.contractNote = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var contractNote = {

    initUI: function (id, token) {
      // Initialize the user interface as soon as the page is ready.
      $('#generate-button').click(async function (e) {
        e.preventDefault()

        let $buttonText = $('#generate-button-text')
        utils.showSpinnerFor($buttonText, 'right')

        const res = await fetch(`/clients/api/v2/contract_notes/generate/${id}/`, {
          headers: {
            'Authorization': `Token ${token}`
          }
        })
        const blob = await res.blob()
        const url = URL.createObjectURL(blob)

        // We create a dummy anchor element and click it to download the file
        const a = document.createElement('a')
        a.href = url
        a.download = `contract-note-${id}.pdf`;
        const node = document.body.appendChild(a)
        a.click()

        // And then delete the dummy anchor element
        document.body.removeChild(node)
        utils.hideSpinnerFor($buttonText)
      })
    }
  }

  return contractNote
})); // eslint-disable-line semi
