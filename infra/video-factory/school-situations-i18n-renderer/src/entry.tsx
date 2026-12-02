import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {Master} from './Master';
import {sceneAt} from './timing';
import type {MasterProps} from './theme';

const defaults: MasterProps = {topic:'tortes-egyenlet', language:'en', direction:'ltr', sceneFrames:[200,157,358,356], goldStart:715, blackStart:1011,
  dogAsset:'brand/kylo-dog.png', subtitles:[], title:['', ''], cta:'', topicQuestion:'', domain:'kylo.study', shots:{}, groups:{}};
function Root() {
  return <Composition id="SchoolSituationsI18n" component={Master} width={1080} height={1920} fps={30}
    durationInFrames={1071} defaultProps={defaults} calculateMetadata={({props}) => {
      sceneAt(0, props.sceneFrames);
      return {durationInFrames: props.sceneFrames.reduce((a, b) => a + b, 0), props};
    }}/>;
}
registerRoot(Root);
