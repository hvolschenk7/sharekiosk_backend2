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

    initFields: function (clientType) {
      // Replace hyphens in slug with underscores
      clientType = clientType.replace('-', '_')

      if (clientType === 'individual') {
        // Set default dividend withholding tax percentage for individuals and estate late
        $('#id_client-dwt_percentage').val(20)

        // Set date of birth from ID number
        $('#id_juristic_person_individual-identifier').on('change', function () {
          if ($('#id_juristic_person_individual-identifier_type').find(':selected').text().includes('(checked)')) {
            var date = new moment($(this).val().substring(0, 6), 'YYMMDD').toDate()
            $('#id_juristic_person_individual-date_of_birth').val(moment(date).format('YYYY-MM-DD'))
          }
        })
      } else if (clientType === 'company' || clientType === 'trust') {
        // Set default dividend withholding tax exemption code for organizations
        // $('#id_client-dwt_exemption_code').val('64F(a)');

        // Set default tax year-end for new companies.
        $('.select-dateinyear-day').val('28')
        $('.select-dateinyear-month').val('2')
      } else {
        console.error('Unknown client type ' + clientType)
      }

      $('#id_user-email').one('change', function () {
        $('#id_contact-email_address').val($(this).val())
      })

      $('#id_postal-checkbox').on('change', function () {
        if ($(this).is(':checked')) {
          $('#id_postal-pane').fadeOut('slow', function () {
            $('#id_postal-pane').addClass('invisible')
            $('#id_postal_address-line_1').removeAttr('required')
            $('#id_postal_address-city').removeAttr('required')
          })
        } else {
          $('#id_postal-pane').removeClass('invisible')
          $('#id_postal-pane').fadeIn('slow')
          $('#id_postal_address-line_1').attr('required')
          $('#id_postal_address-city').attr('required')
        }
      })
    }
  }

  return clientForm
})); // eslint-disable-line semi
