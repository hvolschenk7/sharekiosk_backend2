/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.clientForm = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var clientForm = {

    initFields: function () {
      if ($('#id-client_form_individual').length) {
        // Set default dividend withholding tax percentage for individuals
        $('#id_client-dwt_percentage').val(20)
      } else if ($('#id-client_form_organization').length) {
        // Set default dividend withholding tax exemption code for organizations
        // $('#id_client-dwt_exemption_code').val('64F(a)');

        // Set default tax year-end for new companies.
        $('.select-dateinyear-day').val('28')
        $('.select-dateinyear-month').val('2')
      } else {
        console.error('Unknown form type')
      }

      $('#id_user-email').one('change', function () {
        $('#id_contact-email_address').val($(this).val())
      })

      $('#id_juristic_person_individual-identifier').on('change', function () {
        if ($('#id_juristic_person_individual-identifier_type').find(':selected').val() === 'I') {
          var date = new moment($(this).val().substring(0, 6), 'YYMMDD').toDate()
          $('#id_juristic_person_individual-date_of_birth').val(moment(date).format('YYYY-MM-DD'))
        }
      })

      $('#id_postal-checkbox').on('change', function () {
        if ($(this).is(':checked')) {
          $('#id_postal-pane').fadeOut('slow', function () {
            $('#id_postal-pane').addClass('invisible')
          })
        } else {
          $('#id_postal-pane').removeClass('invisible')
          $('#id_postal-pane').fadeIn('slow')
        }
      })
    }
  }

  return clientForm
})); // eslint-disable-line semi
