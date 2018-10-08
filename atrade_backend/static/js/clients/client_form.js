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

    /**
     * Initialize the form fields. Sets form defaults for different types of juristic persons.
     *
     * @param clientType {string} - The type of client that the form should be initialized for.
     */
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
        messages.error('Unknown client type ' + clientType)
      }

      // Copy user's email address to the contact's email address by default.
      $('#id_user-email').one('change', function () {
        $('#id_contact-email_address').val($(this).val())
      })

      // Checkbox for copying residential address to postal address.
      $('#id_postal-checkbox').on('change', function () {
        let $paneElement = $('#id_postal-pane')
        if ($(this).is(':checked')) {
          $paneElement.fadeOut('slow', function () {
            $paneElement.addClass('invisible')
            $('#id_postal_address-line_1').removeAttr('required')
            $('#id_postal_address-city').removeAttr('required')
          })
        } else {
          $paneElement.removeClass('invisible')
          $paneElement.fadeIn('slow')
          $('#id_postal_address-line_1').attr('required')
          $('#id_postal_address-city').attr('required')
        }
      })
    }
  }

  return clientForm
})); // eslint-disable-line semi
