/*
Formatting hack to get around crispy-forms unfortunate hardcoding
in helpers.FormHelper:

    if template_pack == 'bootstrap4':
        grid_colum_matcher = re.compile('\w*col-(xs|sm|md|lg|xl)-\d+\w*')
        using_grid_layout = (grid_colum_matcher.match(self.label_class) or
                             grid_colum_matcher.match(self.field_class))
        if using_grid_layout:
            items['using_grid_layout'] = True

Issues with the above approach:

1. Fragile: Assumes Bootstrap 4's API doesn't change (it does)
2. Unforgiving: Doesn't allow for any variation in template design
3. Really Unforgiving: No way to override this behavior
4. Undocumented: No mention in the documentation, or it's too hard for me to find
*/
$('.form-group').removeClass('row')

var csrftoken = utils.getCookie('csrftoken')

/**
 * Global configuration for all Javascript elements and libraries.
 */
$(function () {
  // Set CSRF token header for AJAX requests. See: https://docs.djangoproject.com/en/2.1/ref/csrf/#ajax
  $.ajaxSetup({
    beforeSend: function (xhr, settings) {
      if (!utils.csrfSafeMethod(settings.type) && !this.crossDomain) {
        xhr.setRequestHeader('X-CSRFToken', csrftoken)
      }
    }
  })

  // Specify century to use for two-digit dates.
  // See 'Parsing two digit years' section of http://momentjs.com/docs/#/parsing/string-format/
  moment.parseTwoDigitYear = function (yearString) {
    if (parseInt(yearString) <= 15) {
      return parseInt(yearString) + 2000
    } else {
      return parseInt(yearString) + 1900
    }
  }

  // Enable bootstrap popovers for all HTML tags that have the 'data-toggle="tooltip"' attribute.
  $(function () {
    $('[data-toggle="tooltip"]').tooltip()
  })

  // Set polling of various system connection status every 5 minutes.
  connections.updateRegistryConnectionStatus()
  connections.updateMarketDataConnectionStatus()
  connections.updateOrderManagementConnectionStatus()
  connections.updateMarketStatus()

  // TODO: Replace interval with socket connections to eliminate expensive continuous polling.
  let registryHandler = setInterval(connections.updateRegistryConnectionStatus, 300000)
  connections.setRegistryStatusHandler(registryHandler)

  let mdsStatusHandler = setInterval(connections.updateMarketDataConnectionStatus, 300000)
  connections.setMarketDataStatusHandler(mdsStatusHandler)

  let omsStatusHandler = setInterval(connections.updateOrderManagementConnectionStatus, 300000)
  connections.setMarketDataStatusHandler(omsStatusHandler)

  let marketStatusHandler = setInterval(connections.updateMarketStatus, 300000)
  connections.setMarketStatusHandler(marketStatusHandler)

})
