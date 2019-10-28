/* eslint no-undef: "off" */
(function (root, factory) {
  if (typeof define === 'function' && define.amd) {
    define(['jquery'], factory(jQuery))
  } else if (typeof module === 'object' && module.exports) {
    module.exports = factory(jQuery)
  } else {
    root.dashboardOverview = factory(jQuery)
  }
}(this, function ($) {
  'use strict'

  var dashboardOverview = {

    /**
     * Initialize all metrics on dashboard.
     */
    initDashboard: function () {
      utils.registerNoDataHandler()
      dashboardOverview.initStats('client_stats', 365)
      dashboardOverview.initStats('client_stats', 365, 'signup_stats', true)
      dashboardOverview.initTotals('num_trades', 365, 'num_trades', true)
      dashboardOverview.initTotals('trade_value', 365, 'trade_value', true)
      dashboardOverview.initTotals('avg_trade_value', 365, 'avg_trade_value', true)
      dashboardOverview.initTotals('median_trade_value', 365, 'median_trade_value', true)
      dashboardOverview.initTotals('commission', 365, 'commission', true)
      dashboardOverview.initTotals('eff_commission', 365, 'eff_commission', true)
      dashboardOverview.initTotals('deposits', 365, 'deposits', true)
      dashboardOverview.initTotals('withdrawals', 365, 'withdrawals', true)
      dashboardOverview.initDoughnutChart('fica_chart')
      dashboardOverview.initDoughnutChart('client_group_chart')
    },

    /**
     * Ajax call for retrieving and rendering statcards that contain chart information.
     *
     * @param   {string}    targetURL   The target view name for retrieving the statcard data.
     * @param   {int}       periodDays  The number of preceding days to retrieve stats for.
     * @param   {string}    targetID    The id of the HTML element containing the dashboard-statcard class
     * @param   {boolean}   compare     'true' if stats should be compared with the previous period.
     */
    initStats: function (targetURL, periodDays, targetID, compare) {
      if (typeof targetID === 'undefined') {
        // Fall back to using url target as the element target
        targetID = targetURL
      }

      let $target = $('#' + targetID)
      utils.showSpinnerFor($target)

      let url = '/dashboards/' + targetURL + '/' + periodDays + '/'
      if (compare === true) {
        url += 'compare/'
      }

      let ajaxCall = $.ajax({
        url: url,
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        // Format change percentage and indicator.
        let change = data['change']
        let changeIndicator = '<small class="pl-3 delta-indicator delta-'
        if (change > 0) {
          changeIndicator += 'positive'
        } else {
          changeIndicator += 'negative'
        }
        changeIndicator += '">' + utils.formatAmount(change) + '%</small>'

        $target.find('h3').append('<span>' + data['count'] + '</span>' + changeIndicator)

        let ctx = $target.find('canvas').get(0).getContext('2d')
        let datasets = data['datasets']
        for (let i = 0; i < datasets.length; i++) {
          datasets[i].borderColor = 'rgba(255,255,255,.65)'
          datasets[i].pointRadius = 0
          datasets[i].backgroundColor = 'rgb(105,155,216)'
        }

        new Chart(ctx, { // eslint-disable-line no-new
          type: 'line',
          data: {
            labels: data['labels'],
            datasets: datasets
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            tooltips: {
              enabled: false
            },
            legend: {
              display: false
            },
            scales: {
              xAxes: [{
                display: false
              }],
              yAxes: [{
                display: false
              }]
            },
            animation: {
              animateScale: true,
              animateRotate: true
            }
          }
        })
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        messages.error('Error getting ' + targetID + ' stats - ' + xhr.status + ': ' + err, false)
      })

      ajaxCall.always(function () {
        // Hide loading spinner and show the statcard and chart.
        // target.children(':first').removeClass('d-flex').addClass('d-none')
        utils.hideSpinnerFor($target)
        $target.children('.invisible').removeClass('invisible')
      })
    },

    /**
     * Ajax call for retrieving and rendering simple numeric statistics.
     *
     * @param   {string}    targetURL   The target view name for retrieving the statcard data.
     * @param   {int}       periodDays  The number of preceding days to retrieve stats for.
     * @param   {string}    targetID    The id of the HTML element containing the class where this should be rendered
     * @param   {boolean}   compare     'true' if stats should be compared with the previous period.
     */
    initTotals: function (targetURL, periodDays, targetID, compare) {
      if (typeof targetID === 'undefined') {
        // Fall back to using url target as the element target
        targetID = targetURL
      }

      let $target = $('#' + targetID)
      utils.showSpinnerFor($target)

      let url = '/dashboards/' + targetURL + '/' + periodDays + '/'
      if (compare === true) {
        url += 'compare/'
      }

      let ajaxCall = $.ajax({
        url: url,
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        // Format change percentage and indicator.
        let change = data['change']
        let changeIndicator = '<small class="pl-3 delta-indicator delta-'
        if (change > 0) {
          changeIndicator += 'positive'
        } else {
          changeIndicator += 'negative'
        }
        changeIndicator += '">' + utils.formatAmount(change) + '%</small>'

        $target.find('h3').append('<span>' + data['total'] + '</span>' + changeIndicator)
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        messages.error('Error getting ' + targetID + ' stats - ' + xhr.status + ': ' + err, false)
      })

      ajaxCall.always(function () {
        // Hide loading spinner and show the statistics.
        // target.children(':first').removeClass('d-flex').addClass('d-none')
        utils.hideSpinnerFor($target)
        $target.children('.invisible').removeClass('invisible')
      })
    },

    /**
     * Ajax call for retrieving and rendering doughnut charts.
     *
     * @param   {string}    targetURL   The target view name for retrieving the chart data.
     * @param   {string}    targetID    The id of the HTML div element that the chart should be rendered in.
     */
    initDoughnutChart: function (targetURL, targetID) {
      if (typeof targetID === 'undefined') {
        // Fall back to using url target as the element target
        targetID = targetURL
      }

      let $target = $('#' + targetID)
      utils.showSpinnerFor($target)

      let url = '/dashboards/' + targetURL + '/'

      let ajaxCall = $.ajax({
        url: url,
        type: 'GET'
      })

      ajaxCall.done(function (data) {
        let scheme = new ColorScheme()
        scheme.from_hex('3e6ea9') // Start the scheme
          .scheme('analogic')
          .variation('light')

        let colors = scheme.colors()
        let chartColours = []

        for (let i = 0; i < data.datasets.length; i++) {
          chartColours = []
          for (let j = 0; j < data.datasets[i].data.length; j++) {
            chartColours.push('#' + colors[Math.min(j, colors.length - 1)])
            data.datasets[i].backgroundColor = chartColours
          }
        }

        // Add custom label below the chart instead of using chart.js label features.
        let label = '<span>' + data['datasets'][0]['label'] + '</span>' + '<h6>' + data['labels'].join(', ') + '</h6>'
        $target.find('div .text-center').append(label)

        let ctx = $target.find('canvas').get(0).getContext('2d')

        new Chart(ctx, { // eslint-disable-line no-new
          type: 'doughnut',
          data: data,
          options: {
            cutoutPercentage: 80,
            responsive: true,
            legend: {
              display: false
            },
            animation: {
              animateScale: true,
              animateRotate: true
            },
            tooltips: {
              callbacks: {
                label: function (tooltipItem, data) {
                  let allData = data.datasets[tooltipItem.datasetIndex].data
                  let tooltipLabel = data.labels[tooltipItem.index]
                  let tooltipData = allData[tooltipItem.index]
                  let total = 0
                  for (let i in allData) {
                    total += allData[i]
                  }
                  let tooltipPercentage = (tooltipData / total) * 100
                  return tooltipLabel + ': ' + utils.thousandsSeparator(tooltipData) +
                    ' (' + utils.formatAmount(tooltipPercentage) + '%)'
                }
              }
            }
          }
        })
      })

      ajaxCall.fail(function (xhr, errmsg, err) {
        messages.error('Error rendering ' + name + ' - ' + xhr.status + ': ' + err, false)
      })

      ajaxCall.always(function () {
        // Hide loading spinner and show the statcard and chart.
        utils.hideSpinnerFor($target)
        $target.children('.invisible').removeClass('invisible')
      })
    }
  }

  return dashboardOverview
})); // eslint-disable-line semi
