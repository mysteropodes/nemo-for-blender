// Détoure les sujets de chaque image avec Vision, le modèle livré avec macOS 14 et plus : rien à installer, rien n'est envoyé.
// osascript -l JavaScript roto_vision.js <images> <masques> <numéros séparés par des virgules>
// Rend <masques>/<numéro>_<sujet>.png, puis <numéro>.ok avec le nombre de sujets. Attend les images pas encore écrites.
ObjC.import('Vision'); ObjC.import('AppKit'); ObjC.import('CoreImage')
function run(a) {
  const [images, masques, liste] = a, ctx = $.CIContext.context, gris = $.NSColorSpace.deviceGrayColorSpace.CGColorSpace, fm = $.NSFileManager.defaultManager
  for (const k of liste.split(',')) {
    const p = `${images}/${k}.jpg`, e = Ref()
    for (let n = 0; !fm.fileExistsAtPath(p); n++) {
      if (n > 1500) return 'délai'                      // 30 s sans nouvelle image : Blender est parti
      $.NSThread.sleepForTimeInterval(.02)
    }
    const h = $.VNImageRequestHandler.alloc.initWithURLOptions($.NSURL.fileURLWithPath(p), $({})), r = $.VNGenerateForegroundInstanceMaskRequest.alloc.init
    let n = 0
    if (!h.performRequestsError($([r]), e)) { $(ObjC.unwrap(e[0].localizedDescription)).writeToFileAtomicallyEncodingError(`${masques}/erreur.txt`, true, 4, null); return 'erreur' }
    if (Number(r.results.count)) {                       // JavaScript reçoit ce nombre en texte, et « 0 » y est vrai
      const o = r.results.objectAtIndex(0), tous = o.allInstances
      for (let i = tous.firstIndex; n < tous.count; i = tous.indexGreaterThanIndex(i)) {
        const b = o.generateScaledMaskForImageForInstancesFromRequestHandlerError($.NSIndexSet.indexSetWithIndex(i), h, e)
        ctx.writePNGRepresentationOfImageToURLFormatColorSpaceOptionsError($.CIImage.imageWithCVPixelBuffer(b), $.NSURL.fileURLWithPath(`${masques}/${k}_${++n}.png`), $.kCIFormatL8, gris, $({}), e)
      }
    }
    $(String(n)).writeToFileAtomicallyEncodingError(`${masques}/${k}.ok`, true, 4, null)
  }
}
