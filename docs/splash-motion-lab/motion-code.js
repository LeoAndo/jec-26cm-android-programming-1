'use strict';
function motionFrames(id, s) {
  const amount = s.amount;
  const ratio = amount / 100;
  const fadingTransform = (from, to) => [
    { transform: from, opacity: 1 }, { transform: to, opacity: 0 }
  ];
  switch (id) {
    case 'fade':
      return [{ opacity: 1 }, { opacity: ratio }];
    case 'slide': {
      const horizontal = s.option === 'left' || s.option === 'right';
      const negative = s.option === 'up' || s.option === 'left';
      const axis = horizontal ? 'translateX' : 'translateY';
      return fadingTransform(axis + '(0%)', axis + '(' + (negative ? -amount : amount) + '%)');
    }
    case 'zoom':
      return fadingTransform('scale(1)', 'scale(' + (s.option === 'in' ? 1 + ratio : 1 - ratio) + ')');
    case 'rotate':
      return fadingTransform('rotate(0deg)', 'rotate(' + (s.option === 'cw' ? amount : -amount) + 'deg)');
    case 'bounce':
      return [0, -amount, 0]
        .map(y => ({ transform: 'translateY(' + y + '%)' }));
    case 'pulse':
      return [1, 1 + ratio, 1].map(scale => ({ transform: 'scale(' + scale + ')' }));
    default:
      throw new RangeError('未対応のアニメーションです。');
  }
}

function motionParameters(id, s) {
  if (!Number.isSafeInteger(s.duration) || s.duration <= 0 || !Number.isSafeInteger(s.amount)) {
    throw new RangeError('再生時間と調整値には整数を指定してください。');
  }
  const params = ['int durationMs = ' + s.duration + '; // 再生時間（ミリ秒）'];
  function addInt(name, description) {
    params.push('int ' + name + ' = ' + s.amount + '; // ' + description);
  }
  switch (id) {
    case 'fade':
      addInt('endOpacityPercent', '終了時の不透明度（%）');
      break;
    case 'slide':
      if (!['up','down','left','right'].includes(s.option)) throw new RangeError('移動方向を選んでください。');
      addInt('distancePercent', '移動距離（横移動は絵の幅、縦移動は高さに対する%）');
      params.push('String direction = "' + s.option + '"; // 方向（up・down・left・right）');
      break;
    case 'zoom':
      if (!['in', 'out'].includes(s.option)) throw new RangeError('拡大・縮小を選んでください。');
      addInt('scaleChangePercent', '大きさの変化量（元の大きさに対する%）');
      params.push('boolean zoomIn = ' + (s.option === 'in') + '; // true は拡大、false は縮小');
      break;
    case 'rotate':
      if (!['cw', 'ccw'].includes(s.option)) throw new RangeError('回る向きを選んでください。');
      params.push('int rotationDegrees = ' + (s.option === 'cw' ? s.amount : -s.amount) +
        '; // 回転角度（プラスで時計回り、マイナスで反時計回り）');
      break;
    case 'bounce':
      addInt('jumpHeightPercent', '跳ねる高さ（絵の高さに対する%）');
      break;
    case 'pulse':
      addInt('pulsePercent', 'ふくらむ割合（元の大きさに対する%）');
      break;
    default:
      throw new RangeError('未対応のアニメーションです。');
  }
  return params.join('\n');
}

function motionJava(id, s) {
  const prep = [];
  const chain = [];
  function endAction(indent) {
    return [
      indent + '.withEndAction(() -> {',
      indent + '    splashScreenView.remove();',
      indent + '})',
      indent + '.start();'
    ];
  }
  function twoStep(firstLines, secondLines) {
    chain.push(
      'icon.animate()',
      ...firstLines.map(line => '        ' + line),
      '        .setDuration(durationMs / 2)',
      '        .withEndAction(() -> {',
      '            icon.animate()',
      ...secondLines.map(line => '                    ' + line),
      '                    .setDuration(durationMs / 2)',
      ...endAction('                    '),
      '        })',
      '        .start();'
    );
  }
  function oneStep(lines) {
    chain.push(
      'icon.animate()',
      ...lines.map(line => '        ' + line),
      '        .setDuration(durationMs)',
      ...endAction('        ')
    );
  }
  switch (id) {
    case 'fade':
      oneStep(['.alpha(endOpacityPercent / 100f)']);
      break;
    case 'slide':
      prep.push(
        'boolean horizontal = direction.equals("left") || direction.equals("right");',
        'boolean negative = direction.equals("up") || direction.equals("left");',
        'float distance = (horizontal ? icon.getWidth() : icon.getHeight()) * distancePercent / 100f;',
        'float endPosition = negative ? -distance : distance;'
      );
      oneStep([
        '.translationX(horizontal ? endPosition : 0f)',
        '.translationY(horizontal ? 0f : endPosition)',
        '.alpha(0f)'
      ]);
      break;
    case 'zoom':
      prep.push('float endScale = 1f + (zoomIn ? scaleChangePercent : -scaleChangePercent) / 100f;');
      oneStep(['.scaleX(endScale)', '.scaleY(endScale)', '.alpha(0f)']);
      break;
    case 'rotate':
      oneStep(['.rotation(rotationDegrees)', '.alpha(0f)']);
      break;
    case 'bounce':
      prep.push('float top = -icon.getHeight() * jumpHeightPercent / 100f;');
      twoStep(['.translationY(top)'], ['.translationY(0f)']);
      break;
    case 'pulse':
      prep.push('float peakScale = 1f + pulsePercent / 100f;');
      twoStep(['.scaleX(peakScale)', '.scaleY(peakScale)'], ['.scaleX(1f)', '.scaleY(1f)']);
      break;
    default:
      throw new RangeError('未対応のアニメーションです。');
  }
  return [
    motionParameters(id, s), '',
    'getSplashScreen().setOnExitAnimationListener(splashScreenView -> {',
    '    var icon = splashScreenView.getIconView();',
    '    if (icon == null) {',
    '        splashScreenView.remove();',
    '        return;',
    '    }',
    ...prep.map(line => '    ' + line),
    ...chain.map(line => '    ' + line),
    '});'
  ].join('\n');
}
